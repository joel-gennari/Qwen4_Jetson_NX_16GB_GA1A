from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from jetson.speed94 import check


class TestScreen(unittest.TestCase):
    def test_isolated_schedule(self):
        with tempfile.TemporaryDirectory() as parent:
            folder = Path(parent)/'trial'
            check.build(folder, 'group84_fixture')
            jobs = json.loads((folder/'tasks.json').read_text())
            self.assertEqual(jobs['caller_limit'], 128)
            self.assertEqual([c[1] for c in jobs['callers']], ['A','B','A'])
            self.assertEqual([g[-1]['task'][0] for g in jobs['jobs']], [n for n,_ in check.FRESH])
            self.assertEqual([len(g) for g in jobs['jobs']], [13,15,4])
            self.assertIn(check.CANDIDATE, (folder/'runtime.sha256').read_text())
            for line in (folder/'inputs.sha256').read_text().splitlines():
                digest, name = line.split()
                self.assertEqual(sha256((folder/name).read_bytes()).hexdigest(), digest)
            with self.assertRaises(FileExistsError):
                check.build(folder, 'group84_fixture')

    def test_pass_budget(self):
        rows = [dict(case=name, route='coding', finish='stop',
                     timings=dict(cache_n=0, draft_n=40, draft_n_accepted=29,
                                  predicted_n=40, predicted_ms=750))
                for name in sum(check.report.GROUPS, ())]
        stats = check.budget(rows)
        self.assertEqual(stats['passes'], 60)
        self.assertEqual(stats['ms_per_token'], 18.75)
        self.assertEqual(stats['ms_to_save_at_same_yield'], 8.3333)
        self.assertEqual(stats['required_acceptance_pct_at_same_cost'], 85)
        with self.assertRaises(ValueError):
            check.budget(rows[:-1])
        rows[0]['timings']['draft_n'] = 39
        with self.assertRaises(ValueError):
            check.budget(rows)

    def test_original_replay_is_still_separate(self):
        saved = Path(__file__).resolve().parents[2]/'results/2026-12-16/lab-84/comparison'
        with self.assertRaisesRegex(ValueError, 'Schedule changed'):
            check.evaluate(saved)

    def test_recorded_comparison(self):
        root = Path(__file__).resolve().parents[2]/'results/2026-12-17/lab-94/comparison'
        result = check.evaluate(root)
        self.assertEqual(result, json.loads((root/'summary.json').read_text()))
        self.assertFalse(result['qualifies'])
        self.assertEqual(result['equal'], 32)
        self.assertEqual(result['matched_callers'], 3)
