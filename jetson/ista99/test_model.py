import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from jetson.ista99 import bundle, link


class Model(unittest.TestCase):
    def test_trial(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/'lab'
            bundle.build(out)
            shell = (out/'run').read_text()
            subprocess.run(['bash','-n',out/'run'],check=True)
            compile((out/'trial.py').read_text(), 'trial.py', 'exec')
            self.assertIn('trap restore EXIT', shell)
            self.assertIn('start 9>&-', shell)
            self.assertEqual(shell.count('tune/monitor.py'), 3)
            self.assertEqual(shell.count('\narm '), 6)
            self.assertEqual([len(b) for b in json.loads((out/'tasks.json').read_text())['blocks']], [3]*3)

    def test_reject(self):
        with self.assertRaises(ValueError):
            link.dispatch('unknown')
        with self.assertRaises(ValueError):
            link.commands('cc\nld',Path('base'),Path('new'))

    def test_unchanged_scores_and_rejections(self):
        from jetson.ista99.report import LAB, report
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'ista99/pairs'
            root.mkdir(parents=True)
            (root/'exit').write_text('0')
            (root/'qualification.txt').write_text(
                '1310d9fe9e24fad639333b6314cef5fee4678a7da1f8aa89049b6544fcf91f46  iq3.cuh\n')
            telemetry = 'available_MiB,max_C\n1600,44\n'
            for name in ('verify','link'):
                (root/f'{name}.csv').write_text(telemetry)
            for i, mode in enumerate(bundle.MODES):
                source = LAB/'pairs'/str((1,2,5)[i//2])
                cfg = json.loads(source.with_suffix('.json').read_text())
                cfg.update(mode=mode, extra=[], startup_s=22)
                rows = list(map(json.loads, source.with_suffix('.jsonl').read_text().splitlines()[:4]))
                if mode == 'new':
                    cfg.update(extra=['iq3s mode=7'])
                    cfg['loaded'][0] = 'ista99/full/candidate.so'
                for row in rows:
                    row['index'] = i
                    if mode == 'new' and row['kind'] == 'long':
                        row['timings']['predicted_ms'] *= .95
                        row['total_s'] *= .95
                (root/f'{i}.json').write_text(json.dumps(cfg))
                (root/f'{i}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
                (root/f'{i}.exit').write_text('0')
                (root/f'{i}.csv').write_text(telemetry)
            summary = report(root)
            self.assertTrue(summary['retain_isolated'])
            self.assertEqual(summary['wins'], 3)
            rows[1]['sha256'] = '0'*64
            (root/'5.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
            self.assertFalse(report(root)['retain_isolated'])
            cfg['extra'] = []
            (root/'5.json').write_text(json.dumps(cfg))
            with self.assertRaisesRegex(ValueError, 'libraries'):
                report(root)
