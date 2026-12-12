import hashlib
from pathlib import Path
import tempfile
import json
import unittest

from compare import SCHEDULE, suite
from report import references, pooled, report, validate


class TrialTest(unittest.TestCase):
    def setUp(self):
        self.refs = references()

    def row(self, name):
        ref = self.refs[name]
        return dict(case=name, finish=ref['finish'], timings=ref['timings'].copy(),
                    route=ref.get('route','coding'), first_s=ref['first_s'],
                    total_s=ref['total_s'], reference_ast=ref.get('reference_ast'),
                    sha256=hashlib.sha256(ref['answer'].encode()).hexdigest())

    def test_reference_checks(self):
        for key in self.refs:
            validate(self.row(key), self.refs[key])
        for k, v in [('route','coding'),('sha256',''),('case','stock'),('reference_ast',False),
                     ('finish','length'),('first_s',float('nan')),('total_s',float('inf'))]:
            row = self.row('cart')
            row[k] = v
            with self.subTest(k=k), self.assertRaises(ValueError):
                validate(row, self.refs['cart'])
        for k in ('cache_n','prompt_n','predicted_n','predicted_ms'):
            row = self.row('cart')
            row['timings'][k] = -1
            with self.subTest(k=k), self.assertRaises(ValueError):
                validate(row, self.refs['cart'])

    def test_pool(self):
        total = pooled([self.row(k) for k in ('stock','tiles','sphere')])
        self.assertEqual(total['tokens'],2808)
        self.assertAlmostEqual(total['tps'],45.10,places=2)

    def test_schedule(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out/'exit').write_text('0')
            for i,(arm, keys) in enumerate(SCHEDULE):
                rows = [self.row(task[0]) for task,_ in suite(keys)]
                if arm == 'C':
                    for r in rows:
                        r['timings']['predicted_ms'] *= .975
                        r['total_s'] *= .98
                (out/f'{i}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
                (out/f'{i}.exit').write_text('0')
                (out/f'{i}.csv').write_text('max_C,available_MiB\n44,2100\n')
            summary = report(out)
            self.assertEqual([x['meets_screen'] for x in summary['comparisons']], [False,True,True])
            (out/'2.csv').write_text('max_C,available_MiB\n44,1800\n')
            self.assertFalse(any(x['meets_screen'] for x in report(out)['comparisons']))
            (out/'3.jsonl').write_text('')
            with self.assertRaises(ValueError):
                report(out)
