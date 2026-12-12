"""Synthetic fixture and scoring tests. Never read or execute model replies."""
import ast
from collections import Counter
from itertools import groupby
import json
import unittest
from unittest.mock import patch

from quality.round16 import cases, score
from quality.round16.fixtures import FIXTURES, PARAMETERS


def reference_quota(events, limit, window):
    if min(limit, window) <= 0 or any(x[0] > y[0] for x, y in zip(events, events[1:])):
        return None
    accepted = []
    result = []
    for t, user in events:
        count = sum(u == user and t - stamp < window for stamp, u in accepted)
        result.append(count < limit)
        if result[-1]:
            accepted.append((t, user))
    return result


def reference_changes(rows):
    totals = Counter()
    for label, delta in rows:
        totals[label] += delta
    return {key: value for key, value in totals.items() if value}


class FrozenCases(unittest.TestCase):
    def test_prompts_and_fixtures(self):
        self.assertEqual({name for name, *_ in cases.FUNCTIONS}, set(FIXTURES))
        self.assertEqual(len({name for name, *_ in cases.TASKS}), 7)
        self.assertEqual(sum(map(len, FIXTURES.values())), 32)
        for name, prompt, limit, truth in cases.FUNCTIONS:
            self.assertIn(name + "(" + ", ".join(PARAMETERS[name]) + ")", prompt)
            self.assertEqual(limit, 768)
            self.assertIsNone(truth)
        refs = {
            "compact_runs": lambda values: [[n, len(list(items))] for n, items in groupby(values)],
            "row_peaks": lambda grid: [row.index(max(row)) if row else -1 for row in grid],
            "net_changes": reference_changes,
            "allowed": reference_quota,
        }
        for name, fixtures in FIXTURES.items():
            for args, expected in fixtures:
                self.assertEqual(json.dumps(refs[name](*args), sort_keys=True),
                                 json.dumps(expected, sort_keys=True))

    def test_json(self):
        a = [4, 8, 1, 6, 2]
        expected = (list(range(11, -4, -4)), [x*x for x in range(-3, 3) if x % 2], a[-2:] + a[:-2])
        for (name, _, _, truth), ref in zip(cases.JSON_CHECKS, expected, strict=True):
            self.assertEqual(ref, truth)
            self.assertTrue(score.score(name, json.dumps(ref))["solved"])
        for answer, label in [("```json\n[9,1,1]\n```", "malformed_json"),
                              ("[9,NaN,1]", "malformed_json"), ("[9,true,true]", "wrong_json_type"),
                              ("[9.0,1,1]", "wrong_json_type"), ("[9,1,2]", "wrong_json_value")]:
            self.assertEqual(score.score("json_filter", answer)["status"], label)

    @patch.object(score, "grade")
    def test_no_worker_for_nonanswers(self, grader):
        with self.assertRaises(ValueError):
            score.score("quota", "timing answer")
        self.assertEqual(score.score("allowed", "", "length")["status"], "cutoff")
        self.assertEqual(score.score("json_stride", "", None)["status"], "unexpected_stop")
        for text, label in [("not code!", "parse"), ("class Quota: pass", "signature"),
                            ("def allowed(events, window, limit): pass", "signature"),
                            ("def allowed(events, limit, window=10): pass", "signature"),
                            ("def allowed(events, limit, window):\n def second(): pass", "unsupported"),
                            ("def allowed(events, limit, window) -> list: pass", "unsupported")]:
            result = score.score("allowed", text)
            self.assertEqual(result["status"], label)
            self.assertEqual(result["total"], 14)
        grader.assert_not_called()

    @patch.object(score, "grade")
    def test_typed_results_do_not_override_failures(self, grader):
        grader.side_effect = [["mutated", "wrong"] + ["pass"]*12,
                              ["pass", "pass", "wrong"] + ["pass"]*11]
        result = score.score("allowed", "```py\ndef allowed(events, limit, window): pass\n```")
        self.assertEqual(result, dict(status="mixed", passed=11, total=14, solved=False,
                                      counts={"mutated":1, "wrong":1, "wrong_output_type":1, "pass":11}))
        self.assertEqual(grader.call_args_list[0].args[0], "allowed")
        label, src, checks = grader.call_args_list[1].args
        self.assertEqual(label, "has_expected_type")
        self.assertEqual(len(checks), 14)
        self.assertEqual(ast.parse(src).body[0].body[0].name, "allowed")
        self.assertIn("isinstance(x, bool)", src)

    @patch.object(score, "grade")
    def test_restricted_worker_errors_propagate(self, grader):
        grader.side_effect = RuntimeError("sandbox unavailable")
        with self.assertRaises(RuntimeError):
            score.score("row_peaks", "def row_peaks(grid): pass")
