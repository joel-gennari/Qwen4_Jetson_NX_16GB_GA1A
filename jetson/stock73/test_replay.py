from pathlib import Path
import json
import subprocess
import tempfile
import unittest

from jetson.stock73 import bundle, report


class TestReplay(unittest.TestCase):
    def test_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'trial'
            bundle.build(out)
            for name in ('run', 'session'):
                subprocess.run(['bash', '-n', out/name], check=True)
            run = (out/'run').read_text()
            session = (out/'session').read_text()
            self.assertIn('stock:0 boost:0 boost:1 stock:1 stock:2 boost:2', run)
            self.assertIn('cmp profile profile.boost72\n', run)
            self.assertIn('down72/full', session)
            self.assertIn('measure.py', session)
            self.assertIn('done <boost72.sha256', session)
            self.assertNotIn('group15', session)
            jobs = sum(json.loads((out/'jobs.json').read_text()), [])
            self.assertEqual(len({task[0] for task in jobs}), 15)
            self.assertEqual([sum(task[3] == k for task in jobs) for k in ('long','edit','short')],
                             [6, 3, 6])
            self.assertFalse((out/'cases.py').exists())

    def test_matching(self):
        task = bundle.blocks()[0][0]
        row = dict(name=task[0], kind='long', block=0, engine='stock',
                   prompt_sha256=report.digest(task[1]), routes=[], draft_n=0, cache_n=0,
                   thought=False, finish='stop', predicted_n=10, predicted_ms=600,
                   wall_s=1, answer_sha256='a'*64)
        report.validate(row, task, 'stock', 0)
        for key, wrong in [('prompt_sha256', 'a'*64), ('thought', True), ('cache_n', 1),
                           ('routes', ['coding']), ('draft_n', 10), ('predicted_n', 1537),
                           ('finish', 'error'), ('predicted_ms', 0), ('block', 1)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                report.validate(dict(row, **{key: wrong}), task, 'stock', 0)

    def test_pooling(self):
        rows = [dict(predicted_n=20, predicted_ms=1000, wall_s=1.5),
                dict(predicted_n=90, predicted_ms=3000, wall_s=3.5)]
        self.assertEqual(report.rates(rows)['generation_tps'], 27.5)
        self.assertEqual(report.rates(rows)['request_tps'], 22)

    def test_expected_ast(self):
        reference = next(e for t, e in bundle.requests(1, False, True) if t[0] == 'rename_key')
        self.assertEqual(report.edit_hash(reference),
                         '606574fd8678edc8b089c64afbcda807e89f9a437cd12629cdf998d110f49399')
