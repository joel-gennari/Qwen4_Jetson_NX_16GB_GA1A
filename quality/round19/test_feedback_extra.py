"""Check supplemental inputs against handwritten callers and both seeded defects."""
import json
import unittest

from quality.round19 import caller_extra, feedback, test_feedback, test_projects_check
from quality.round19.feedback_extra import EXTRA


class FeedbackExtraTests(unittest.TestCase):
    def test_caller_cases(self):
        projects = [(test_feedback, task) for task in feedback.TASKS]
        projects.extend((test_projects_check, task) for task in test_projects_check.TASKS
                        if task[0] in {"edge_rule", "map_tiles"})
        self.assertEqual(len(EXTRA), 18)
        self.assertCountEqual(EXTRA, [task[0] for _, task in projects])

        for bank, (name, _, first, second, caller) in projects:
            with self.subTest(project=name):
                cases = EXTRA[name]
                self.assertEqual(len(cases), 3)
                prior = caller[2] + caller[3] + caller_extra.EXTRA.get(name, [])
                seen = {json.dumps(args) for args, _ in prior}
                run = getattr(bank.Caller, name)
                a, b = getattr(bank.Fixed, first[0]), getattr(bank.Fixed, second[0])
                bad_a, bad_b = getattr(bank.Broken, first[0]), getattr(bank.Broken, second[0])
                for args, expected in cases:
                    before = json.dumps(args, allow_nan=False)
                    self.assertEqual(json.loads(before), args)
                    self.assertNotIn(before, seen)
                    seen.add(before)
                    actual = run(a, b, *args)
                    self.assertIs(type(actual), type(expected))
                    self.assertEqual(actual, expected, args)
                    self.assertEqual(json.dumps(args), before)

                for left, right in ((bad_a, b), (a, bad_b), (bad_a, bad_b)):
                    self.assertTrue(any(run(left, right, *args) != expected
                                        for args, expected in cases))
