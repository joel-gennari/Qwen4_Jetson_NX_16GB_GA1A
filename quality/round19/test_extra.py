"""Validate additional inputs against the two handwritten reference banks."""
import json
import unittest

from quality.round19.extra import EXTRA
from quality.round19 import test_logic, test_logic_check


class ExtraReasoningCases(unittest.TestCase):
    def test_cases(self):
        names = set()
        for bank in (test_logic, test_logic_check):
            for name, params, _, _, public, hidden in bank.TASKS:
                self.assertNotIn(name, names)
                names.add(name)
                self.assertEqual(len(EXTRA[name]), 3)
                seen = {json.dumps(args) for args, _ in public + hidden}
                for args, want in EXTRA[name]:
                    with self.subTest(task=name, args=args):
                        before = json.dumps(args, allow_nan=False)
                        self.assertNotIn(before, seen)
                        seen.add(before)
                        self.assertEqual(len(args), len(params.split(', ')))
                        actual = getattr(bank.Fixed, name)(*args)
                        self.assertIs(type(actual), type(want))
                        self.assertEqual(actual, want)
                        self.assertEqual(json.dumps(args), before)
        self.assertEqual(set(EXTRA), names)
        self.assertEqual(len(names), 32)
