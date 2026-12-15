import json
import unittest

from quality.operations77 import trial


class Evaluation(unittest.TestCase):
    def test_schedule(self):
        call = json.dumps(dict(op='schedule', jobs='J1', policy='shortest', tie_break='name'))
        for question, expected in trial.examples():
            row = dict(arm='tool', finish='stop')
            self.assertEqual(trial.outcome(question, expected, row, call), 'pass')
            self.assertEqual(trial.outcome(question, expected, row, '{}'), 'invalid_call')
            row['arm'] = 'direct'
            for text, verdict in [(json.dumps(expected), 'pass'), ('[false]', 'format'),
                                  ('[]', 'incorrect'), ('Answer '+str(expected), 'format')]:
                self.assertEqual(trial.outcome(question, expected, row, text), verdict)
            row['finish'] = 'length'
            self.assertEqual(trial.outcome(question, expected, row, str(expected)), 'cutoff')
        self.assertEqual([j['requests'][0][0] for j in trial.jobs()], ['direct', 'tool'] * 3)

    def test_local_dispatch_against_independent_orders(self):
        from random import Random
        from quality.calculation51.solve import solve
        from quality.operations77.questions import reference
        rng = Random(77)
        template = next(trial.examples())[0]
        header, tail = template.split(': ')
        _, footer = tail.split('. ', 1)
        for i in range(120):
            pairs = [(rng.randrange(15), rng.randrange(1, 9)) for _ in range(2+i % 5)]
            jobs = [f'({chr(65+j)},{a},{d})' for j, (a, d) in enumerate(pairs)]
            rng.shuffle(jobs)
            question = header+': '+', '.join(jobs)+'. '+footer
            _, op, result = solve(question, self.fail, explicit=True)
            self.assertEqual(op['op'], 'schedule')
            self.assertTrue(trial.grade(result, reference(pairs)))
            with self.assertRaises(ValueError):
                solve(question.replace(', breaking ties by alphabetically earliest name', ''),
                      self.fail, explicit=True)
        for question, expected in trial.examples():
            self.assertTrue(trial.grade(solve(question, self.fail, explicit=True)[2], expected))
