"""Policy invariants and supervised preview. All inputs are synthetic."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from ga1a_worker import retry
from quality.stall66.check import check


class RetryTests(unittest.TestCase):
    def setUp(self):
        self.state = retry.new_state(max_retries=4)

    def record_failure(self, change="x", check="caller", evidence="", step="tag"):
        attempt = retry.reserve(self.state, step, evidence=evidence)
        retry.finish(self.state, attempt, outcome="failed", change=change, check=check)

    def test_disposable_fixture(self):
        expected = Path("results/2026-12-15/lab-66/summary.json")
        self.assertEqual(check(), json.loads(expected.read_text()))

    def test_same_candidate_saved_across_restart(self):
        self.record_failure("same edit", "wrong value")
        self.state = json.loads(json.dumps(self.state))
        attempt = retry.reserve(self.state, "tag")
        gate = retry.preflight(self.state, attempt, change="same edit")
        self.assertFalse(gate["allowed"])
        self.assertEqual(gate["reason"], "repeated_change")
        retry.finish(self.state, attempt, outcome="failed", change="same edit", check="duplicate")
        self.assertEqual(retry.decide(self.state, "tag")["action"], "request_evidence")
        self.assertTrue(retry.decide(self.state, "tax")["allowed"])
        self.assertNotIn("same edit", json.dumps(self.state))
        self.assertNotIn("wrong value", json.dumps(self.state))

    def test_same_check_different_changes_and_cosmetic_differences(self):
        self.record_failure("try one", "caller mismatch")
        second = retry.decide(self.state, "tag")
        self.assertEqual(second["action"], "change_approach")
        self.assertEqual(second["remaining_step"], 4)
        self.record_failure("try two", "  caller\n mismatch ")
        self.assertEqual(retry.decide(self.state, "tag")["reason"], "repeated_check")
        with self.assertRaisesRegex(ValueError, "repeated_check"):
            retry.reserve(self.state, "tag")
        self.assertEqual(len(self.state["attempts"]), 2)

    def test_oscillation(self):
        self.record_failure("a", "x")
        self.record_failure("b", "y")
        attempt = retry.reserve(self.state, "tag")
        self.assertFalse(retry.preflight(self.state, attempt, change="a")["allowed"])
        retry.finish(self.state, attempt, outcome="failed", change="a", check="duplicate")
        self.assertEqual(retry.decide(self.state, "tag")["reason"], "repeated_change")

    def test_alternating_checks(self):
        self.record_failure("a", "x")
        self.record_failure("b", "y")
        self.record_failure("c", "x")
        self.assertEqual(retry.decide(self.state, "tag")["reason"], "repeated_check")

    def test_fresh_evidence_retains_cost(self):
        self.record_failure("a", "x", "caller1")
        self.record_failure("b", "x", "caller1")
        self.assertFalse(retry.decide(self.state, "tag")["allowed"])
        status = retry.decide(self.state, "tag", evidence="caller2")
        self.assertEqual(status["action"], "use_evidence")
        self.assertEqual(status["remaining_step"], 3)
        attempt = retry.reserve(self.state, "tag", evidence="caller2")
        self.assertTrue(retry.preflight(self.state, attempt, change="a")["allowed"])
        retry.finish(self.state, attempt, outcome="failed", change="a", check="x")
        self.assertEqual(retry.decide(self.state, "tag", evidence="caller1")["reason"], "stale_evidence")
        self.assertTrue(retry.decide(self.state, "tag", evidence="caller2")["allowed"])
        self.record_failure("b", "y", "caller3")
        self.record_failure("c", "z", "caller4")
        self.assertEqual(retry.decide(self.state, "tag", evidence="caller5")["reason"], "step_limit")

    def test_zero_retries_and_job_ceiling(self):
        self.state = retry.new_state(max_retries=0, max_attempts=2)
        self.record_failure()
        self.assertEqual(retry.decide(self.state, "tag", evidence="new")["reason"], "step_limit")
        self.record_failure(step="weight")
        self.assertEqual(retry.decide(self.state, "more")["reason"], "job_limit")

    def test_interrupted_reservation(self):
        first = retry.reserve(self.state, "one")
        state = json.loads(json.dumps(self.state))
        self.assertEqual(retry.decide(state, "two")["action"], "reconcile")
        with self.assertRaisesRegex(ValueError, "pending"):
            retry.reserve(state, "two")
        retry.finish(state, first, outcome="interrupted")
        second = retry.reserve(state, "one")
        with self.assertRaises(ValueError):
            retry.finish(state, first, outcome="passed")
        retry.finish(state, second, outcome="interrupted")
        self.assertEqual(retry.decide(state, "one")["reason"], "repeated_interruption")
        self.assertTrue(retry.decide(state, "two")["allowed"])

    def test_cancel_before_and_after_reserve(self):
        with self.assertRaisesRegex(ValueError, "cancelled"):
            retry.reserve(self.state, "tag", cancelled=True)
        self.assertEqual(len(self.state["attempts"]), 0)
        attempt = retry.reserve(self.state, "tag")
        self.assertFalse(retry.preflight(self.state, attempt, change="x", cancelled=True)["allowed"])
        self.assertEqual(retry.decide(self.state, "tag", cancelled=True)["action"], "stop")

    def test_untrusted_and_malformed_records(self):
        for bad in (True, -1, "2", 3.5, 10000):
            with self.assertRaises(ValueError):
                retry.new_state(max_retries=bad)
        with self.assertRaises(ValueError):
            retry.new_state(max_attempts=0)
        with self.assertRaises(ValueError):
            retry.reserve(self.state, "../escape")
        attempt = retry.reserve(self.state, "tag")
        with self.assertRaises(ValueError):
            retry.finish(self.state, attempt, outcome="failed", check="   ")
        with self.assertRaises(ValueError):
            retry.finish(self.state, True, outcome="passed")
        with self.assertRaises(ValueError):
            retry.finish(self.state, attempt, outcome="interrupted", change="pending")
        retry.finish(self.state, attempt, outcome="passed", change="done")
        with self.assertRaises(ValueError):
            retry.finish(self.state, attempt, outcome="passed")
        self.assertEqual(retry.decide(self.state, "tag")["reason"], "passed")
        self.assertTrue(retry.decide(self.state, "tag", evidence="changed")["allowed"])
        self.state["attempts"][0]["change"] = "broken"
        with self.assertRaises(ValueError):
            retry.decide(self.state, "tag")

    def test_preview(self):
        self.record_failure("a")
        self.record_failure("b")
        data = json.dumps(dict(state=self.state, ready={"tag": "", "weight": ""}, cancelled=False))
        cmd = [sys.executable, "-B", "-m", "ga1a_worker.retry"]
        result = subprocess.run(cmd, input=data, capture_output=True, text=True, check=True)
        preview = json.loads(result.stdout)
        self.assertFalse(preview["tag"]["allowed"])
        self.assertTrue(preview["weight"]["allowed"])
        for invalid in ('{"a": 1, "a": 2}', data.replace('false', '0'), 'x'):
            bad = subprocess.run(cmd, input=invalid, capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual(bad.stdout, "")
