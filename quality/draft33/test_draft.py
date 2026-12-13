"""Check the recorded response hashes without invoking a model or executing answers."""
import hashlib
import json
from pathlib import Path
import unittest


class Evidence(unittest.TestCase):
    def test_proposals_and_overrides(self):
        data = json.loads(Path('results/2026-12-13/lab-33/run.json').read_text())
        rows = data['rows']
        self.assertEqual(len(rows), 10)
        for row in rows:
            self.assertTrue(row['thought'])
            self.assertEqual(row['finish'], 'stop')
            self.assertGreater(row['wall_s'], 0)
            self.assertEqual(row['cache_n'], 0 if row['stage'] == 'check' else 13)
        for i, pair in enumerate([('43', '76'), ('82', '35'), ('97', '24')]):
            plan, first, second = rows[3*i:3*i+3]
            self.assertTrue(plan['asked'] and plan['proposed'])
            self.assertEqual((first['stage'], second['stage']), ('proposal', 'override'))
            for row, value in zip((first, second), pair):
                self.assertTrue(row['correct'])
                self.assertEqual(row['expected'], value)
                self.assertEqual(row['answer_sha256'], hashlib.sha256(value.encode()).hexdigest())
        # The known false positive must remain visible.
        self.assertEqual(rows[-1]['name'], 'control')
        self.assertTrue(rows[-1]['asked'] and rows[-1]['proposed'])
