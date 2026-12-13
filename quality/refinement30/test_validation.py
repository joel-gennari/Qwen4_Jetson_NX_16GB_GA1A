from collections import Counter
import json
from pathlib import Path
import unittest

from quality.refinement30.cases import fixtures
from quality.refinement30.validation import domain


class SecondaryTests(unittest.TestCase):
    def test_additional_inputs(self):
        cases = Counter((tuple(xs), k) for xs, k in domain())
        self.assertEqual(len(cases), 7763)
        self.assertEqual(set(cases.values()), {1})
        for i, (xs, k) in enumerate(fixtures()):
            for arg in ([xs] if i < 42 else [xs[::2], xs[1::2]]):
                self.assertNotIn((tuple(arg), k), cases)

    def test_all_primary_solves_included(self):
        folder = Path(__file__).resolve().parents[2]/'results/2026-12-13/lab-30'
        primary = json.loads((folder/'run.json').read_text())
        extra = json.loads((folder/'validation.json').read_text())
        self.assertEqual(extra['cases'], sum(1 for _ in domain()))
        solved = [r for r in primary['solve']['rows'] if r['status'] == 'pass']
        for row, check in zip(solved, extra['rows'], strict=True):
            for key in ('name', 'arm', 'answer_sha256'):
                self.assertEqual(row[key], check[key])
            self.assertEqual(sum(check['counts'].values()), extra['cases'])
            self.assertGreater(check['grade_s'], 0)

    def test_precision_replay(self):
        folder = Path(__file__).resolve().parents[2]/'results/2026-12-13/lab-30'
        primary = json.loads((folder/'run.json').read_text())
        extra = json.loads((folder/'precision.json').read_text())
        n = int(extra['prior_reading'])
        values = [n + delta for delta in extra['increments']]
        self.assertEqual(extra['expected'], [int(v > n) for v in values])
        rows = {r['arm']: r for r in primary['solve']['rows'] if r['name'] == 'alerts'}
        self.assertEqual(rows.keys(), extra['rows'].keys())
        for arm, check in extra['rows'].items():
            self.assertEqual(rows[arm]['answer_sha256'], check['answer_sha256'])
            self.assertEqual(check['checks'], ['pass' if (v > n/1) == (v > n) else 'wrong'
                                               for v in values])
