import json
import unittest

from quality.overlap34.problems import PROBLEMS, cases
from quality.overlap34.report import OUT, summary


class OverlapTests(unittest.TestCase):
    def test_boundaries(self):
        expected = [('pack', [4], 7, 0), ('badge', [[0, -1, 0]], 0, 2),
                    ('tally', [[2, -1, 2]], 8, 4), ('credit', [15], 49, 40)]
        for name, args, first, last in expected:
            self.assertIn((args, first), list(cases(name, 0)))
            self.assertIn((args, last), list(cases(name, 1)))
        self.assertEqual(sum(len(list(cases(n, 0))) for n, *_ in PROBLEMS), 7998)

    def test_measured_pairs(self):
        data = json.loads((OUT/'run.json').read_text())
        self.assertEqual(summary(data), json.loads((OUT/'summary.json').read_text()))
        for r in data['rows']:
            self.assertEqual(r['reused'], r['arm'] == 'accept')
            self.assertTrue(r['thought'])
            self.assertEqual(r['finish'], 'stop')
        data['rows'][0]['calls'][-1] = 'changed'
        with self.assertRaises(ValueError):
            summary(data)

    def test_longer_correction_penalty(self):
        rows = json.loads((OUT/'stress.json').read_text())['rows']
        penalties = []
        for n in (900, 1850, 2900):
            wait, early = sorted((r for r in rows if r['n']==n), key=lambda r:r['active'])
            self.assertEqual(wait['plan_sha256'], early['plan_sha256'])
            self.assertTrue(wait['correct'] and early['correct'])
            self.assertEqual(wait['answer_sha256'], early['answer_sha256'])
            penalties.append(early['wait_s']-wait['wait_s'])
        self.assertEqual(sum(x > 1 for x in penalties), 2)
