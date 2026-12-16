"""Functional checks against disposable text data. No candidate code runs."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from ga1a_worker import engine, jobs, recovery
from ga1a_worker.test_engine import Model, PowerLoss


FAILURE = [dict(rule="total", detail="Count both rows, including the last one.")]


def totals(contract, files):
    if contract != "private_v1":
        raise KeyError(contract)
    total = sum(map(int, files["rows"].splitlines()))
    return [] if files["sum"] == f"{total}\n" else FAILURE


class FunctionalChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root = base / "project"
        self.root.mkdir()
        self.queue = jobs.Queue(base / "state")
        self.target = self.root / "sum"
        self.target.write_text("0\n")
        (self.root / "rows").write_text("2\n3\n")
        self.step = dict(id="add", target="sum", work="Add the rows.", reads=["rows"],
                         needs=[], verify="private_v1", checks=[dict(id="line", path="sum", contains="\n")])
        self.plan = dict(goal="Report the total.", rules=[], steps=[self.step],
                         integration=[dict(id="independent", path="sum", exact="5\n")])

    def submit(self, automatic=True):
        self.key = self.queue.submit(self.root, self.plan, allow_read=True, allow_edits=automatic)["id"]

    def control(self, command="status", digest=None):
        return engine.control(self.queue, self.key, command, digest)

    def once(self, model, verifier=totals):
        self.queue = jobs.Queue(self.queue.root)
        engine.serve(self.queue, model, once=True, verifier=verifier)
        return self.control()

    def test_plan_and_scope(self):
        for invalid in (None, True, "run this", "", "a" * 65, "../check", {"id": "test"}):
            self.step["verify"] = invalid
            with self.assertRaises(ValueError):
                jobs.validate(self.plan)
        self.step["verify"] = "private_v1"
        self.submit()
        with self.queue.locked() as fd:
            record = self.queue.load(fd, self.key)
            record["plan"]["steps"][0].pop("verify")
            with self.assertRaises(ValueError):
                self.queue.workspace(record)

    def test_preflight_retry_and_final(self):
        self.submit()
        model = Model("2", "5")
        verifier = Mock(side_effect=totals)
        with patch.object(recovery.Workspace, "propose", side_effect=AssertionError):
            first = self.once(model, verifier)
        self.assertEqual(first["diagnostics"], {"add": FAILURE})
        self.assertIsNone(first["digest"])
        self.assertEqual(self.target.read_text(), "0\n")
        self.assertNotIn("previous_candidate", model.sent[0])
        final = self.once(model, verifier)
        self.assertEqual((final["status"], final["attempts"]), ("complete", 2))
        self.assertNotIn("diagnostics", final)
        self.assertEqual(model.sent[1]["files"], {"sum": "0\n", "rows": "2\n3\n"})
        self.assertEqual(model.sent[1]["previous_candidate"], "2\n")
        self.assertEqual(model.sent[1]["previous_candidate_diagnostics"], FAILURE)
        for hidden in ("private_v1", "independent", "5\\n"):
            self.assertNotIn(hidden, str(model.sent))
        self.assertEqual([call.args[1]["sum"] for call in verifier.call_args_list], ["2\n", "5\n", "5\n"])

    def test_direct_reads_only_and_isolated_inputs(self):
        (self.root / "other").write_text("private")
        self.step.update(reads="dependencies", needs=["rows"])
        self.plan["steps"].insert(0, dict(id="rows", target="rows", work="Fill rows.", reads=["other"],
                                         needs=[], checks=[dict(id="rows", path="rows", exact="2\n3\n")]))
        self.submit()
        seen = []

        def verify(key, files):
            seen.append(set(files))
            result = totals(key, files)
            files.clear()
            return result

        engine.serve(self.queue, Model("5"), drain=True, verifier=verify)
        self.assertEqual(seen, [{"rows", "sum"}] * 2)
        self.assertEqual(self.control()["status"], "complete")

    def test_strong_match_does_not_bypass_verifier(self):
        self.step["checks"] = [dict(id="current", path="sum", exact="0\n")]
        self.submit()
        result = self.once(Model("2"))
        self.assertEqual(result["satisfied"], [])
        self.assertEqual(result["failed"], {"add": ["total"]})
        self.assertEqual(result["attempts"], 1)

    def test_missing_callback_and_malformed_results(self):
        self.submit()
        paused = self.once(Model(), None)
        self.assertEqual((paused["reason"], paused["attempts"]), ("verifier_unavailable", 0))
        self.control("resume")
        paused = self.once(Model("5"), Mock(side_effect=ValueError("hidden test data")))
        self.assertEqual((paused["status"], paused["reason"]), ("paused", "verifier_unavailable"))
        self.assertNotIn("hidden", str(paused))
        self.assertEqual(self.target.read_text(), "0\n")
        self.control("cancel")
        for result in (None, False, {}, (), [None], [{}], FAILURE * 4, [dict(FAILURE[0], extra="secret")],
                       [dict(rule="bad id", detail="x")], [dict(rule="bad", detail="x" * 257)],
                       [dict(rule="bad", detail="a\nb")], [dict(rule="bad", detail=" ")]):
            self.submit()
            paused = self.once(Model("5"), Mock(return_value=result))
            self.assertEqual(paused["reason"], "verifier_unavailable")
            self.assertEqual(self.target.read_text(), "0\n")
            self.control("cancel")

    def test_recheck_on_approval_and_restart(self):
        self.submit(automatic=False)
        result = self.once(Model("5"))
        self.assertEqual(result["status"], "waiting_approval")
        self.control("approve", result["digest"])
        self.assertEqual(self.once(Model(), None)["reason"], "verifier_unavailable")
        self.assertEqual(self.target.read_text(), "0\n")
        self.control("resume")
        with patch.object(recovery.Workspace, "apply", side_effect=AssertionError):
            rejected = self.once(Model(), Mock(return_value=FAILURE))
        self.assertEqual(rejected["diagnostics"], {"add": FAILURE})
        self.assertEqual(self.target.read_text(), "0\n")
        with self.assertRaises(ValueError):
            self.control("approve", result["digest"])

    def test_invalid_and_cancelled_images_never_reach_callback(self):
        self.submit()
        verifier = Mock(return_value=[])
        for invalid in ("5\0", "5" * recovery.MAX_FILE):
            result = self.once(Model(invalid), verifier)
            self.assertEqual(result["failed"], {"add": ["invalid_reply"]})
        self.control("cancel")
        self.submit()
        model = Model()

        def complete(prepared, cancelled):
            self.control("cancel")
            return "5", {}

        model.complete = complete
        self.assertEqual(self.once(model, verifier)["status"], "cancelled")
        verifier.assert_not_called()
        self.assertEqual(self.target.read_text(), "0\n")

    def test_restart_after_exchange_and_cancel(self):
        self.submit()
        with patch.object(recovery.Workspace, "verify", side_effect=PowerLoss), self.assertRaises(PowerLoss):
            self.once(Model("5"))
        self.assertEqual(self.target.read_text(), "5\n")
        self.assertEqual(self.once(Model(), None)["reason"], "verifier_unavailable")
        self.control("resume")
        result = self.once(Model(), Mock(return_value=FAILURE))
        self.assertEqual(result["done"], [])
        self.assertEqual(result["failed"], {"add": ["total"]})
        self.assertEqual(self.target.read_text(), "0\n")
        self.assertEqual(self.control("cancel")["status"], "cancelled")

    def test_final_recheck_after_later_edit(self):
        self.plan["steps"].append(dict(id="rows", target="rows", work="Revise rows.", needs=["add"],
                                       reads=[], checks=[dict(id="rows", path="rows", exact="2\n4\n")]))
        self.submit()
        engine.serve(self.queue, Model("5", "2\n4"), drain=True, verifier=totals)
        self.assertEqual(self.control()["reason"], "final_checks")
        self.assertEqual(self.control()["failed"], {"add": ["total"]})

    def test_final_error_resumes_without_repeating_edit(self):
        self.submit()
        paused = self.once(Model("5"), Mock(side_effect=[[], None]))
        self.assertEqual((paused["status"], paused["reason"]), ("paused", "verifier_unavailable"))
        inode = self.target.stat().st_ino
        self.control("resume")
        final = self.once(Model())
        self.assertEqual((final["status"], final["attempts"]), ("complete", 1))
        self.assertEqual(self.target.stat().st_ino, inode)

    def test_changing_details_cannot_reset_retry_budget(self):
        self.submit()
        verifier = Mock(side_effect=[FAILURE, [dict(rule="total", detail="Still missing a row.")]])
        engine.serve(self.queue, Model("2", "3"), drain=True, verifier=verifier)
        self.assertEqual(self.control()["stops"], {"add": "repeated_check"})
        self.assertEqual(self.target.read_text(), "0\n")

    def test_repeat_budget_bound_to_verified_plan(self):
        self.plan.update(thinking=100, max_tokens=1024)
        for invalid in (None, False, -2, 0, 100, 99, 1024, 1025, 512.0, "512"):
            self.step["repeat_thinking"] = invalid
            with self.assertRaises(ValueError):
                jobs.validate(self.plan)
        self.step["repeat_thinking"] = 512
        del self.step["verify"]
        with self.assertRaises(ValueError):
            jobs.validate(self.plan)
        self.step["verify"] = "private_v1"
        self.submit()
        with self.queue.locked() as fd:
            record = self.queue.load(fd, self.key)
            record["plan"]["steps"][0]["repeat_thinking"] = 900
            with self.assertRaises(ValueError):
                self.queue.workspace(record)

    def test_repeat_once_requires_approval_and_preserves_normal_requests(self):
        self.plan.update(thinking=0, max_tokens=1024)
        self.step["repeat_thinking"] = 512
        self.submit(automatic=False)
        model = Model("2", "3", "5")
        with patch.object(model, "prepare", wraps=model.prepare) as prepare:
            for _ in range(3):
                result = self.once(model)
            self.assertEqual([c.kwargs for c in prepare.call_args_list],
                             [dict(thinking=t, max_tokens=1024) for t in (0, 0, 512)])
        self.assertEqual(result["status"], "waiting_approval")
        self.assertEqual(self.target.read_text(), "0\n")
        self.assertEqual(model.sent[2], dict(model.sent[1], previous_candidate="3\n"))
        self.assertEqual([r.get("repeat_thinking") for r in result["usage"]], [None, None, 512])
        self.assertEqual(result["usage"][-1]["wall_s"], 2)
        self.control("approve", result["digest"])
        self.assertEqual(self.once(Model())["status"], "complete")
        self.assertEqual(self.target.read_text(), "5\n")

    def test_repeat_never_increases_step_or_job_allowance(self):
        self.step["repeat_thinking"] = 1024
        for retries, total, reason in [(1, 10, "step_limit"), (3, 2, "job_limit")]:
            self.plan.update(max_retries=retries, max_attempts=total)
            self.submit()
            engine.serve(self.queue, Model("2", "3"), drain=True, verifier=totals)
            self.assertEqual(self.control()["stops"], {"add": reason})
            self.assertEqual(self.control()["attempts"], 2)
            self.control("cancel")

    def test_repeat_only_for_distinct_host_rejections(self):
        self.step.update(repeat_thinking=1024, source_only=True)
        self.plan["max_retries"] = 5
        collision = Mock(return_value=[dict(rule="remove_filename_header", detail="Conflict")])
        for first, second, check, reason in (
            ("2", "2", totals, "repeated_change"),
            ("sum\n2", "sum\n3", totals, "repeated_check"),
            ("sum\n2", "3", collision, "repeated_check"),
            ("2", "sum\n3", collision, "repeated_check"),
        ):
            self.submit()
            engine.serve(self.queue, Model(first, second), drain=True, verifier=check)
            self.assertEqual(self.control()["stops"], {"add": reason})
            self.assertEqual(self.control()["attempts"], 2)
            self.control("cancel")

    def test_repeat_failure_is_terminal_even_with_changed_rule(self):
        self.step.update(repeat_thinking=1024)
        self.plan["max_retries"] = 5
        for last in (FAILURE, [dict(rule="different", detail="Another check failed.")]):
            self.submit()
            verifier = Mock(side_effect=[FAILURE, FAILURE, last])
            engine.serve(self.queue, Model("2", "3", "4"), drain=True, verifier=verifier)
            self.assertEqual(self.control()["stops"], {"add": "repeated_check"})
            self.assertEqual(self.control()["attempts"], 3)
            self.assertEqual(self.target.read_text(), "0\n")
            self.control("cancel")

    def test_repeat_reservation_survives_crash(self):
        self.step.update(repeat_thinking=1024)
        self.plan["max_retries"] = 5
        self.submit()
        model = Model("2", "3", PowerLoss())
        self.once(model)
        self.once(model)
        with self.assertRaises(PowerLoss):
            self.once(model)
        self.assertEqual(self.control()["usage"][-1],
                         dict(step="add", attempt=3, repeat_thinking=1024))
        self.once(Model())  # Reconcile the interrupted call.
        self.assertEqual(self.once(Model())["stops"], {"add": "repeated_check"})
        self.assertEqual(self.control()["attempts"], 3)
        self.assertEqual(self.target.read_text(), "0\n")

    def test_first_repair_default_bound_before_restart(self):
        self.plan.update(thinking=0, max_tokens=2048)
        self.submit(automatic=False)
        self.assertNotIn("repair_thinking", self.step)
        with self.queue.locked() as fd:
            record = self.queue.load(fd, self.key)
            self.assertEqual(record["plan"]["steps"][0]["repair_thinking"], 512)
            record["plan"]["steps"][0]["repair_thinking"] = 0
            with self.assertRaises(ValueError):
                self.queue.workspace(record)
        model = Model("2", "5")
        with patch.object(model, "prepare", wraps=model.prepare) as prepare:
            self.once(model)
            result = self.once(model)
        self.assertEqual([c.kwargs["thinking"] for c in prepare.call_args_list], [0, 512])
        self.assertEqual(result["status"], "waiting_approval")
        self.assertEqual(result["usage"][-1]["repair_thinking"], 512)
        self.assertEqual(self.target.read_text(), "0\n")
        self.control("approve", result["digest"])
        self.assertEqual(self.once(Model())["status"], "complete")

    def test_first_repair_scope_and_override(self):
        self.plan.update(thinking=0, max_tokens=2048)
        size = len(recovery._json(self.plan).encode())
        with patch.object(recovery, "MAX_FILE", (size + 1) // 2):
            jobs.validate(self.plan)
            with self.assertRaisesRegex(ValueError, "Oversized plan"):
                jobs._new_plan(self.plan)
        for invalid in (None, False, -2, 2048, 512.0, "512"):
            self.step["repair_thinking"] = invalid
            with self.assertRaises(ValueError):
                jobs.validate(self.plan)
        self.step.update(repair_thinking=256, repeat_thinking=512)
        with self.assertRaises(ValueError):
            jobs.validate(self.plan)
        del self.step["repeat_thinking"]
        del self.step["verify"]
        with self.assertRaises(ValueError):
            jobs.validate(self.plan)
        del self.step["repair_thinking"]
        self.assertNotIn("repair_thinking", jobs._new_plan(self.plan)["steps"][0])
        self.step["verify"] = "private_v1"
        for initial, cap, explicit, expected in [
                (0, 2047, None, 0), (512, 3072, None, 512), (0, 3072, 0, 0),
                (0, 3072, 768, 768), (0, 3072, None, 512)]:
            self.step.pop("repair_thinking", None)
            if explicit is not None:
                self.step["repair_thinking"] = explicit
            self.plan.update(thinking=initial, max_tokens=cap)
            self.submit()
            model = Model("3", "4")
            with patch.object(model, "prepare", wraps=model.prepare) as prepare:
                engine.serve(self.queue, model, drain=True, verifier=totals)
            self.assertEqual([c.kwargs["thinking"] for c in prepare.call_args_list], [initial, expected])
            self.assertEqual(self.control()["stops"], {"add":"repeated_check"})
            self.assertEqual(self.target.read_text(), "0\n")
            self.control("cancel")

    def test_first_repair_requires_last_host_failure(self):
        self.step.update(source_only=True)
        self.plan.update(thinking=0, max_retries=4)
        self.submit()
        model = Model("sum\n2", "3", "```\n5\n```", "5")
        with patch.object(model, "prepare", wraps=model.prepare) as prepare:
            engine.serve(self.queue, model, drain=True, verifier=totals)
        self.assertEqual([c.kwargs["thinking"] for c in prepare.call_args_list], [0,0,512,0])
        self.assertEqual(self.control()["status"], "complete")

    def test_first_repair_preserves_old_queues_and_caps(self):
        self.plan.update(thinking=0)
        with patch.object(jobs, "_new_plan", side_effect=lambda p:p):
            self.submit()
        model = Model("2","5")
        with patch.object(model, "prepare", wraps=model.prepare) as prepare:
            engine.serve(self.queue, model, drain=True, verifier=totals)
        self.assertEqual([c.kwargs["thinking"] for c in prepare.call_args_list], [0,0])
        self.plan.update(max_attempts=1)
        self.submit()
        engine.serve(self.queue, Model("2"), drain=True, verifier=totals)
        self.assertEqual(self.control()["stops"], {"add":"job_limit"})
