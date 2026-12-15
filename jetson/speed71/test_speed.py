import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from jetson.speed71 import bundle, pair, report


class Benchmark(unittest.TestCase):
    def test_collect(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            bundle.build(root/'trial')
            jobs = json.loads((root/'trial/tasks.json').read_text())
            self.assertEqual([len(job) for job in jobs],[13,15,4])
            for i,arm in enumerate(report.ORDER):
                group=jobs[i//2]
                rows=[]
                for job in group:
                    row=dict(case=job['task'][0],different=[],finish='stop',route='coding',sha256='a'*64)
                    row.update(job['expected'])
                    r = {'cache_n':0,'predicted_ms':1000 if arm=='A' else 900}
                    for k in ('prompt_n','predicted_n','draft_n','draft_n_accepted'):
                        r[k]=row.pop(k,100)
                    row.update(timings=r,total_s=r['predicted_ms']/1000+0.1)
                    rows.append(row)
                (root/f'{i}.exit').write_text('0')
                (root/f'{i}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
                (root/f'{i}.csv').write_text('max_C,available_MiB\n48,2100\n')
            self.assertTrue(report.report(root)['qualifies'])
            rows[-1]['sha256']='b'*64
            (root/'5.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
            self.assertFalse(report.report(root)['qualifies'])
            (root/'4.exit').write_text('1')
            with self.assertRaises(ValueError):
                report.report(root)

    def test_parse(self):
        self.assertTrue(pair.parsed('func','def func(): pass'))
        self.assertFalse(pair.parsed('func','def stale(): pass'))
        self.assertFalse(pair.parsed('func','def func(:'))

    def test_markers(self):
        from jetson.speed71.dispatch import paths
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            markers = 'GA1A_DOWN72 xs mode=4\nGA1A_DOWN72 xxs mode=5\nGA1A_DOWN72 s mode=4\n'
            for i, arm in enumerate(report.ORDER):
                (root/f'{i}.server.log').write_text(markers if arm=='B' else '')
            self.assertEqual(len(paths(root)),6)
            (root/'5.server.log').write_text(markers.replace('mode=5','mode=4'))
            with self.assertRaises(ValueError):
                paths(root)
            (root/'5.server.log').write_text('')
            with self.assertRaises(ValueError):
                paths(root)

    def test_promotion(self):
        from jetson.speed71 import release, worker
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            release.build(root/'live')
            worker.build(root/'replay')
            self.assertEqual((root/'live/boost72.sha256').read_bytes(),
                             (root/'replay/boost72.sha256').read_bytes())
            self.assertIn('cmp profile profile.boost72', (root/'replay/run').read_text())
            self.assertNotIn('boost.sha256', (root/'replay/run').read_text())
            self.assertIn('down72/full', (root/'live/boost72.sha256').read_text())

    def test_promotion_requires_matching_library(self):
        from jetson.speed71 import release
        import shutil
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/'comparison'
            shutil.copytree(release.EVIDENCE, root)
            (root/'libraries.txt').write_text('')
            with self.assertRaises(ValueError):
                release.validate(root)
