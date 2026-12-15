"""Deterministic crash boundaries and policy checks. Candidate text is never executed."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ga1a_worker import engine, jobs, provider, recovery
from quality.worker68.check import check, example


class PowerLoss(BaseException):
    pass


class Model:
    def __init__(self, *answers):
        self.answers = iter(answers)
        self.sent = []

    def prepare(self, messages, **opts):
        self.sent.append(json.loads(messages[-1]["content"]))
        return messages

    def complete(self, prepared, cancelled):
        self.assert_active = not cancelled()
        answer = next(self.answers)
        if isinstance(answer, BaseException):
            raise answer
        return answer, dict(wall_s=2)


class WorkerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.queue = jobs.Queue(self.base / "private")
        self.root = self.base / "copy"
        self.root.mkdir()
        self.flag = self.root / "flags.txt"
        self.label = self.root / "label.txt"
        self.flag.write_text("off\n")
        self.label.write_text("original")
        self.plan = example()
        self.plan["steps"][1]["checks"][1]["exact"] = "revised"

    def submit(self, automatic=True):
        self.key = self.queue.submit(self.root, self.plan, allow_read=True, allow_edits=automatic)["id"]

    def act(self, command="status", digest=None):
        return engine.control(self.queue, self.key, command, digest)

    def run_job(self, *answers, once=False):
        engine.serve(self.queue, Model(*answers), once=once, drain=not once)
        return self.act()

    def test_cli(self):
        summary = Path("results/2026-12-15/lab-68/scripted.json")
        self.assertEqual(check(), json.loads(summary.read_text()))

    def test_cancel_approval_and_scoped_reads(self):
        self.submit(False)
        with self.assertRaises(ValueError):
            self.queue.submit(self.root, self.plan, allow_read=True)
        model = Model("active")
        engine.serve(self.queue, model, drain=True)
        self.assertEqual(set(model.sent[0]["files"]), {"flags.txt"})
        self.assertNotIn("checks", model.sent[0])
        self.assertIn("active", self.act("diff")["diff"])
        digest = self.act()["digest"]
        self.assertEqual(self.act("cancel")["status"], "cancelled")
        with self.assertRaises(ValueError):
            self.act("approve", digest)
        self.assertEqual(self.flag.read_text(), "off\n")
        self.submit()

    def test_stale_approval_and_blocked_cancellation(self):
        self.submit(False)
        digest = self.run_job("active")["digest"]
        self.flag.write_text("manual")
        with self.assertRaises(ValueError):
            self.act("approve", digest)
        self.assertEqual(self.act("cancel")["reason"], "cancel_conflict")
        with self.assertRaises(ValueError):
            self.queue.submit(self.root, self.plan, allow_read=True)
        self.assertEqual(self.flag.read_text(), "manual")

    def test_unacknowledged_write_cancel(self):
        self.submit()
        with patch.object(recovery.Workspace, "verify", side_effect=PowerLoss):
            with self.assertRaises(PowerLoss):
                self.run_job("active")
        self.assertEqual(self.flag.read_text(), "active\n")
        self.assertEqual(self.act("cancel")["status"], "cancelled")
        self.assertEqual(self.flag.read_text(), "off\n")
        self.submit()

    def test_interrupted_approval_does_not_grant_write(self):
        self.submit(False)
        propose = recovery.Workspace.propose

        def crash(*args, **kwargs):
            propose(*args, **kwargs)
            raise PowerLoss

        with patch.object(recovery.Workspace, "propose", crash), self.assertRaises(PowerLoss):
            self.run_job("active")
        recovered = self.run_job()
        self.assertEqual(recovered["status"], "waiting_approval")
        self.assertEqual(self.flag.read_text(), "off\n")
        self.act("approve", recovered["digest"])
        with patch.object(recovery.Workspace, "verify", side_effect=PowerLoss), self.assertRaises(PowerLoss):
            self.run_job()
        inode = self.flag.stat().st_ino
        status = self.run_job(once=True)
        self.assertEqual(status["done"], ["flag"])
        self.assertEqual(status["attempts"], 1)
        self.assertEqual(inode, self.flag.stat().st_ino)

    def test_automatic_failure_reverts_before_retry(self):
        self.submit()
        model = Model("bad", "active", "revised")
        engine.serve(self.queue, model, drain=True)
        self.assertEqual(self.act()["status"], "complete")
        self.assertEqual(model.sent[0]["files"], model.sent[1]["files"])
        self.assertEqual(model.sent[1]["last_failed_checks"], ["flag"])
        self.assertEqual(self.label.read_text(), "revised")
        self.label.write_text("manual")
        self.assertEqual(self.act()["status"], "blocked")

    def test_interrupted_model_request(self):
        self.submit()
        with self.assertRaises(PowerLoss):
            self.run_job(PowerLoss())
        self.assertEqual(self.act()["status"], "running")
        status = self.run_job("active", "revised")
        self.assertEqual(status["status"], "complete")
        self.assertEqual(status["attempts"], 3)

    def test_unproductive_retry_leaves_independent_work_available(self):
        self.plan["steps"][1].update(needs=[], reads=[], checks=[self.plan["steps"][1]["checks"][1]])
        self.submit()
        status = self.run_job("bad", "bad", "revised")
        self.assertEqual(status["done"], ["name"])
        self.assertEqual(status["stops"]["flag"], "repeated_change")
        self.assertEqual(status["status"], "blocked")
        self.assertEqual(self.flag.read_text(), "off\n")

    def test_budget_and_cutoff(self):
        self.plan["max_attempts"] = 1
        self.submit()
        status = self.run_job(provider.InvalidReply())
        self.assertEqual(status["status"], "blocked")
        self.assertEqual(status["stops"]["flag"], "job_limit")
        self.assertEqual(self.flag.read_text(), "off\n")

    def test_no_call_for_exact_already_satisfied(self):
        self.flag.write_text("active\n")
        self.label.write_text("revised")
        self.submit()
        status = self.run_job()
        self.assertEqual(status["satisfied"], ["flag", "name"])
        self.assertEqual(status["status"], "complete")
        self.assertEqual(status["attempts"], 0)

    def test_digest_and_json_satisfied(self):
        self.flag.write_text('{"ok": true}')
        self.plan["steps"][0]["checks"] = [dict(id="flag", path="flags.txt", json={"ok": True})]
        self.plan["steps"][1]["checks"] = [
            dict(id="label", path="label.txt", sha256=hashlib.sha256(b"original").hexdigest())]
        self.plan["integration"] = self.plan["steps"][1]["checks"]
        self.submit()
        self.assertEqual(self.run_job()["satisfied"], ["flag", "name"])

    def test_weak_check_does_not_skip_and_final_check_can_fail(self):
        self.plan["steps"][0]["checks"] = [dict(id="flag", path="flags.txt", contains="\n")]
        self.plan["integration"] = [dict(id="strict", path="flags.txt", exact="different")]
        self.submit()
        status = self.run_job("active", "revised")
        self.assertEqual(status["satisfied"], [])
        self.assertEqual(status["reason"], "final_checks")
        self.assertEqual(status["failed"]["@integration"], ["strict"])

    def test_caller_regression_after_later_write(self):
        self.plan["steps"][0]["checks"] = [
            self.plan["steps"][0]["checks"][0], dict(id="early", path="label.txt", exact="original")]
        self.submit()
        status = self.run_job("active", "revised")
        self.assertEqual(status["reason"], "final_checks")
        self.assertEqual(status["failed"], {"flag": ["early"]})

    def test_refuse_missing_and_unsafe_authority(self):
        with self.assertRaises(ValueError):
            self.queue.submit(self.root, self.plan, allow_read=False)
        with self.assertRaises(ValueError):
            jobs.parse(b'{"goal":"first", "goal":"second"}')
        for data in (dict(needs=["name"]), dict(target="../escape"), dict(command="echo"),
                     dict(reads=["flags.txt"]), dict(checks=[dict(id="one", path="flags.txt", shell="foo")])):
            plan = deepcopy(self.plan)
            plan["steps"][0].update(data)
            with self.assertRaises(ValueError):
                self.queue.submit(self.root, plan, allow_read=True)
        self.root.chmod(0o755)
        with self.assertRaises(ValueError):
            jobs.Queue(self.root)
        (self.root / ".git").mkdir()
        with self.assertRaises(ValueError):
            jobs.Queue(self.root / "queue")
        self.plan["baseline"] = [dict(id="bad", path="flags.txt", exact="invalid")]
        with self.assertRaises(ValueError):
            self.submit()

    def test_private_record_permissions(self):
        self.submit()
        path = self.queue.root / (self.key + ".job")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        path.write_text(path.read_text().replace('"automatic":true', '"automatic":false'))
        with self.assertRaises(ValueError):
            self.act()
