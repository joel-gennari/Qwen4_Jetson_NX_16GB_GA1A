"""Check the confirmation set offline against literal Python expressions."""
import json
import unittest

from quality.round16.cases import TASKS
from quality.round16.holdout import HOLDOUT
from quality.round16.score import json_status


class ConfirmationCases(unittest.TestCase):
    def test_contract(self):
        names = {name for name, *_ in HOLDOUT}
        self.assertEqual(len(HOLDOUT), 4)
        self.assertEqual(len(names), 4)
        self.assertTrue(names.isdisjoint(name for name, *_ in TASKS))
        for name, prompt, limit, truth in HOLDOUT:
            with self.subTest(name=name):
                self.assertTrue(prompt.endswith("? Return only a JSON array."))
                self.assertEqual(limit, 64)
                self.assertEqual(json_status(json.dumps(truth), truth), "pass")

    def test_reference_values(self):
        references = {
            "json_abs_order": sorted([3, -1, 2, -3, 0], key=abs),
            "json_divmod": list(divmod(29, 6)),
            "json_zip": [a - b for a, b in zip([7, 2, 5], [4, 8, 1])],
            "json_lengths": [len(s) for s in 'red:lime::ox'.split(':')],
        }
        for name, _, _, truth in HOLDOUT:
            with self.subTest(name=name):
                self.assertEqual(truth, references[name])
