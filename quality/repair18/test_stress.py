"""Check the secondary fixtures against the frozen handwritten reference functions."""
import json
import unittest

from quality.repair18.replication import TASKS
from quality.repair18.stress import EXTRA
from quality.repair18.test_replication import Fixed


class ReplicationStressTests(unittest.TestCase):
    def test_additional_inputs(self):
        self.assertEqual(set(EXTRA), {task[0] for task in TASKS})
        for name, params, _, _, examples, hidden in TASKS:
            with self.subTest(function=name):
                self.assertEqual(len(EXTRA[name]), 3)
                seen = {json.dumps(args) for args, _ in examples + hidden}
                reference = getattr(Fixed, name)
                for args, want in EXTRA[name]:
                    key = json.dumps(args, allow_nan=False)
                    self.assertNotIn(key, seen)
                    seen.add(key)
                    self.assertEqual(len(args), len(params.split(', ')))
                    got = reference(*args)
                    self.assertIs(type(got), type(want))
                    self.assertEqual(got, want, args)
                    self.assertEqual(json.dumps(args), key)
