import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from quality.ista131 import bundle
from quality.ista131.bands import bands


class Full(unittest.TestCase):
    def test_skip_gap_and_mixed(self):
        p = bands([(4,1,'reason'),(12,6,'answer'),(16,8,'answer'),(16,8,'reason'),
                   (20,12,'answer')],24,14)
        self.assertEqual(p,dict(reason=[4,1],answer=[4,4],unknown=[16,9]))
        self.assertIsNone(bands([(4,1,'answer'),(4,2,'reason')],4,2))

    def test_isolated(self):
        with TemporaryDirectory() as d:
            out = Path(d)/'test'
            bundle.build(out)
            run = (out/'run').read_text()
            self.assertEqual(run.count('\nowner_idle\n'),2)
            self.assertIn(bundle.ENGINE,run)
            self.assertIn('trap restore EXIT',run)
            subprocess.run(['bash','-n',out/'run'],check=True)
            jobs = json.loads((out/'tasks.json').read_text())
            self.assertEqual(len(jobs),20)
            self.assertEqual(len({j['name'] for j in jobs}),20)
            self.assertEqual({j['budget'] for j in jobs},{512})
            for p in out.glob('*.py'):
                compile(p.read_text(),p.name,'exec')

    def test_do_not_transfer_a_changed_grade(self):
        from quality.ista131.report import compare, CONTROL, data, originals
        rows = data(CONTROL/'1.jsonl')
        base = [dict(r,phases=None,proposed=8,accepted=4,generation_ms=1)
                for r,_ in originals()[:14]]
        full = rows[:2]+base+[dict(r,phases=None) for r in rows[2:]]
        self.assertEqual(compare(full)['verified_prior_solves'],19)
        full[2]['answer_sha256']='different'
        result = compare(full)
        self.assertFalse(result['parity'])
        self.assertEqual(result['verified_prior_solves'],18)
        full[3]['thought'] = False
        with self.assertRaises(ValueError):
            compare(full)

    def test_replay_and_phase_accounting(self):
        from quality.ista131.report import RESULTS, breakdown, data, report
        root = RESULTS/'2026-12-18/lab-131/fullcheck'
        checked = report(root)
        self.assertEqual(checked, json.loads((root/'summary.json').read_text()))
        self.assertTrue(checked['parity'])
        self.assertEqual(checked['verified_prior_solves'], 19)
        self.assertEqual(checked['prior_failures'], ['choose_jobs'])
        rows = data(root/'1.jsonl')[2:]
        rows[0]['phases']['reason'][0] += 4
        with self.assertRaisesRegex(ValueError, 'Unmatched phase totals'):
            breakdown(rows)
