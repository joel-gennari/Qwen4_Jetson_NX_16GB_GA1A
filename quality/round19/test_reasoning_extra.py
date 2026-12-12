"""Check supplemental caller cases against handwritten references and seeded defects."""
import json
import unittest

from quality.round19.reasoning import TASKS
from quality.round19.reasoning_extra import EXTRA
from quality.round19.test_reasoning import Broken, Caller, Fixed


class ReasoningExtraTests(unittest.TestCase):
    def test_caller_cases(self):
        self.assertEqual(len(EXTRA), 16)
        self.assertCountEqual(EXTRA, [task[0] for task in TASKS])
        for name, _, first, second, caller in TASKS:
            with self.subTest(project=name):
                cases = EXTRA[name]
                self.assertEqual(len(cases), 3)
                seen = {json.dumps(args, sort_keys=True) for args, _ in caller[2] + caller[3]}
                run = getattr(Caller, name)
                a, b = getattr(Fixed, first[0]), getattr(Fixed, second[0])
                for args, expected in cases:
                    before = json.dumps(args, allow_nan=False)
                    self.assertEqual(json.loads(before), args)
                    key = json.dumps(args, sort_keys=True)
                    self.assertNotIn(key, seen)
                    seen.add(key)
                    actual = run(a, b, *args)
                    self.assertIs(type(actual), type(expected))
                    self.assertEqual(actual, expected, args)
                    self.assertEqual(json.dumps(args), before)

                bad_a, bad_b = getattr(Broken, first[0]), getattr(Broken, second[0])
                for left, right in ((bad_a, b), (a, bad_b), (bad_a, bad_b)):
                    with self.subTest(left=left.__qualname__, right=right.__qualname__):
                        self.assertTrue(any(run(left, right, *args) != expected
                                            for args, expected in cases))
