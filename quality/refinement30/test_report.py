import json
import unittest

from quality.refinement30.report import OUT, report


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((OUT/'run.json').read_text())
        self.labels = json.loads((OUT/'fidelity.json').read_text())

    def test_replay(self):
        summary = report(self.data, self.labels)
        self.assertEqual(summary, json.loads((OUT/'summary.json').read_text()))
        for arm, stats in summary.items():
            prep = [r for r in self.data['prep']['rows'] if r['arm'] == arm]
            solve = [r for r in self.data['solve']['rows'] if r['arm'] == arm]
            self.assertEqual(stats['requests'], len(prep) + len(solve))
            self.assertAlmostEqual(stats['total_s'], sum(r['wall_s'] for r in prep) +
                                   sum(r['wall_s'] + r['grade_s'] for r in solve), places=4)
            self.assertEqual(stats['final_status'].get('pass', 0), len(stats['solved']))
            self.assertEqual(set(stats['gains']), set(stats['solved']) - set(summary['raw']['solved']))
            self.assertEqual(set(stats['losses']), set(summary['raw']['solved']) - set(stats['solved']))

    def test_reject_changed_controls(self):
        row = self.data['prep']['rows'][0]
        for field, value in [('cached', 2), ('observed', True), ('proposed', 0), ('prompt_sha256', '')]:
            saved = row[field]
            row[field] = value
            with self.assertRaises(ValueError):
                report(self.data, self.labels)
            row[field] = saved

    def test_reject_incomplete(self):
        row = next(r for r in self.data['solve']['rows'] if r['status'] == 'pass')
        row['checks'].pop()
        with self.assertRaises(ValueError):
            report(self.data, self.labels)

    def test_require_fidelity(self):
        self.labels['rewrite'].pop('spread')
        with self.assertRaises(ValueError):
            report(self.data, self.labels)
