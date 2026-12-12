from hashlib import sha256
import unittest

from quality.arrays17.cases import CASES
from quality.arrays17.run import schedule
from quality.arrays17.report import summary


def records():
    expected = {name: truth for name, _, _, truth in CASES}
    return [dict(task=name, category=cat, arm=arm, route='coding', cached=0,
                 prompt_sha256=sha256(text.encode()).hexdigest(), finish='stop',
                 generated=20, generation_ms=500, wall_s=1, observed=arm == 'low',
                 values=expected[name]) for name, cat, text, arm in schedule()]


class Replay(unittest.TestCase):
    def test_gates(self):
        rows = records()
        self.assertFalse(summary(rows)['advance'])
        rows[0]['values'] = [False]
        rows[3]['values'] = [42]
        self.assertTrue(summary(rows)['advance'])
        rows[5]['values'] = [42]
        rows[6]['values'] = None
        rows[8]['finish'] = 'length'
        data = summary(rows)
        self.assertFalse(data['advance'])
        self.assertEqual(data['losses'], [rows[5]['task'], rows[6]['task']])
        self.assertEqual(data['arms']['off']['cutoff'], [rows[8]['task']])
        self.assertEqual(data['arms']['off']['format'], [rows[0]['task']])

    def test_reject_mismatched_data(self):
        rows = records()
        for broken in (rows[:-1], rows[::-1], [dict(rows[0], cached=1)] + rows[1:]):
            with self.assertRaises(ValueError):
                summary(broken)

    def test_replication_order_and_reasoning(self):
        from quality.arrays17.run import REPLICATION
        answers = {name: ans for name, _, _, ans in REPLICATION}
        rows = [dict(task=name, category=cat, arm=arm, route='coding', cached=0,
                     prompt_sha256=sha256(text.encode()).hexdigest(), finish='stop',
                     generated=20, generation_ms=500, wall_s=1, observed=False,
                     values=answers[name]) for name, cat, text, arm in schedule('grammar', REPLICATION)]
        self.assertEqual(summary(rows, 'grammar', REPLICATION)['arms']['off']['solves'], 16)
        rows[0]['observed'] = True
        with self.assertRaises(ValueError):
            summary(rows, 'grammar', REPLICATION)
