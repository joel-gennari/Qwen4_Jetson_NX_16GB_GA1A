"""Offline replay of the short synthetic answers. No network calls."""
import json
from pathlib import Path
import unittest

import doors
import positions
import ring
import runs
import tour


class TestObservations(unittest.TestCase):
    def test_frozen_questions_and_answers(self):
        recorded = json.loads(Path(__file__).with_name("observations.json").read_text())
        cases = [ring.question(), ring.question(4802, 20, 6, 32), tour.question(),
                 doors.question(), positions.question(), runs.question()]
        self.assertEqual(len(recorded), len(cases))
        for case, item in zip(cases, recorded):
            with self.subTest(seed=case["seed"]):
                self.assertEqual(case, {k: item[k] for k in case})
                if item["model"] != "Opus 5 Medium":
                    self.assertEqual(item["status"], "excluded")
                    self.assertNotIn("answer", item)
                    continue
                left, right = [str(v) for k, v in case.items() if k not in ("seed", "prompt")]
                self.assertEqual(left, right)
                observed = item["answer"].replace(", ", ",")
                self.assertEqual(item["status"], "correct" if observed == left else "wrong")
        self.assertEqual([item["status"] for item in recorded],
                         ["excluded", "correct", "correct", "correct", "correct", "wrong"])

    def test_run_lengths(self):
        question = runs.question()
        source = question["prompt"].split()[-1]
        lengths = [len(s) for s in source.split("b") if s]
        self.assertEqual(lengths, [68, 125, 45, 39, 91, 92, 60])
