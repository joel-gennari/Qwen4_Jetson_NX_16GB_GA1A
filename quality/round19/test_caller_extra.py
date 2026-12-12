"""Check the extra cases against handwritten implementations without running model code."""
import json
import unittest

from quality.round19 import test_projects, test_projects_check
from quality.round19.caller_extra import EXTRA


class CallerExtraTests(unittest.TestCase):
    def test_extra_integrations(self):
        banks = (test_projects, test_projects_check)
        names = [task[0] for bank in banks for task in bank.TASKS]
        self.assertEqual(len(set(names)), 24)
        self.assertEqual(set(names), set(EXTRA))
        for bank in banks:
            for name, _, first, second, caller in bank.TASKS:
                self.assertEqual(len(EXTRA[name]), 3)
                seen = {json.dumps(args) for args, _ in caller[2] + caller[3]}
                pipeline = getattr(bank.Caller, name)
                a = getattr(bank.Fixed, first[0])
                b = getattr(bank.Fixed, second[0])
                for args, expected in EXTRA[name]:
                    with self.subTest(name=name, args=args):
                        before = json.dumps(args, allow_nan=False)
                        self.assertEqual(json.loads(before), args)
                        self.assertNotIn(before, seen)
                        seen.add(before)
                        self.assertEqual(len(args), len(caller[0].split(', ')))
                        answer = pipeline(a, b, *args)
                        self.assertIs(type(answer), type(expected))
                        self.assertEqual(answer, expected)
                        self.assertEqual(json.dumps(args), before)
