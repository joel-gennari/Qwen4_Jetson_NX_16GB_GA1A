import unittest

from quality.loading78 import trial


class Grading(unittest.TestCase):
    def test_first_attempt_grades(self):
        t = next(trial.examples())
        for arm in ('menu', 'selected'):
            row = dict(arm=arm, finish='stop')
            for text, grade in [('{"op":"calc","expr":"(534-39)*12/18"}', 'pass'),
                                ('{"op":"calc","expr":"1+3"}', 'incorrect'),
                                ('{"op":"skip"}', 'skip'), ('{"op":"tour"}', 'wrong_operation'),
                                ('{"op":"calc","op":"calc","expr":"330"}', 'invalid_call'),
                                ('{"op":"calc"}', 'invalid_call'), ('330', 'invalid_call')]:
                self.assertEqual(trial.outcome(*t, row, text), grade)
            row['finish'] = 'length'
            self.assertEqual(trial.outcome(*t, row, '{}'), 'cutoff')

    def test_pairs(self):
        cases = list(trial.examples())
        self.assertEqual(len(cases), 12)
        for i, item in enumerate(trial.jobs()):
            op, question, _ = cases[i]
            full, chosen = sorted(item['requests'])
            self.assertIn(question, chosen[1])
            self.assertIn(question, full[1])
            self.assertLess(len(chosen[1]), len(full[1]))
            self.assertIn('{"op":"'+op+'"', chosen[1])
            self.assertEqual(item['requests'][i % 2], full)
