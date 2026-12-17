from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from jetson.ista96 import bundle, report, trial


class Experiment(unittest.TestCase):
    def test_schedule(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/'test'
            bundle.build(root)
            jobs = json.loads((root/'tasks.json').read_text())
            self.assertEqual([len(block) for block in jobs['blocks']], [7, 7, 7])
            self.assertEqual(len({t[0] for block in jobs['blocks'] for t in block}), 21)
            self.assertFalse((root/'repairs.py').exists())
            self.assertTrue(all(task[-1] is None for group in jobs['blocks'] for task in group))

    def test_isolation(self):
        plain, _, paths = trial.launch('plain', 2048, 128, 4, 'Q8_0')
        tuned, _, others = trial.launch('tuned', 2048, 128, 4, 'Q8_0')
        self.assertEqual(plain, tuned)
        self.assertEqual(paths[1:], others[1:])
        self.assertNotEqual(paths[0], others[0])
        self.assertIn('18094', plain)
        self.assertNotIn('8094', plain)
        self.assertIn('127.0.0.1', plain)
        self.assertNotIn('-md', trial.launch('stock', 2048, 128, 0, 'Q8_0')[0])
        control = trial.launch('control', 2048, 128, 4, 'Q8_0')[0]
        self.assertEqual(sum(a != b for a, b in zip(control, plain, strict=True)), 2)

    def test_paired(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'exit').write_text('0')
            for i, mode in enumerate(report.ARMS):
                cfg = dict(mode=mode, block=i//2, context=2048, batch=128, depth=4, draft='Q8_0',
                           dispatch=['s mode=4', 'xs mode=4', 'xxs mode=5'],
                           loaded=['dot-experiment/down72/full/candidate.so'])
                (root/f'{i}.json').write_text(json.dumps(cfg))
                (root/f'{i}.exit').write_text('0')
                (root/f'{i}.csv').write_text('max_C,available_MiB\n48,1440\n')
                items = [trial.SMOKE] + bundle.schedule()['blocks'][i//2]
                kinds = ['smoke','long','long','edit']+['repair']*4
                rows = []
                for task, kind in zip(items, kinds, strict=True):
                    rows.append(dict(case=task[0], index=i, kind=kind, finish='stop',
                                     prompt_sha256=sha256(task[1].encode()).hexdigest(),
                                     correct=True, total_s=1.2, ast=None,
                                     route='edits' if kind in ('edit','repair') else 'coding',
                                     timings=dict(prompt_n=11, predicted_n=20, cache_n=0, predicted_ms=500)))
                path = root/f'{i}.jsonl'
                path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            data = report.report(root)
            self.assertEqual(data['tuned']['long']['generation_tps'], 40)
            self.assertEqual(data['control']['repair']['tokens'], 240)
            rows[-1]['timings']['cache_n'] = 1
            path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            with self.assertRaises(ValueError):
                report.report(root)
