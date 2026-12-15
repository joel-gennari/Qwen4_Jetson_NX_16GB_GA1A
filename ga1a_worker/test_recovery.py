"""Exercise private transaction boundaries with hand-authored disposable files."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ga1a_worker import recovery
from quality.recovery67.check import check, open_project, setup, CHECKS, PATHS


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = setup(tmp.name)
        self.state = self.root.parent / "journal"
        self.target = self.root / PATHS[0]
        self.caller = self.root / PATHS[1]
        self.ws = open_project(self.root)

    def propose(self, value="007", checks=CHECKS):
        return self.ws.propose(PATHS[0], value, expected=self.ws.snapshot(), checks=checks)

    def test_abrupt_termination(self):
        expected = Path("results/2026-12-15/lab-67/summary.json")
        self.assertEqual(check(), json.loads(expected.read_text()))

    def test_requires_approved_candidate_and_digest(self):
        snap = self.ws.snapshot()
        snap[PATHS[0]] = "0" * 64
        with self.assertRaises(ValueError):
            self.ws.propose(PATHS[0], "007", expected=snap, checks=CHECKS)
        d = self.propose()
        self.assertIn("+007", self.ws.diff())
        with self.assertRaises(ValueError):
            self.ws.apply("different")
        self.assertEqual(self.ws.verify()["phase"], "proposed")
        self.assertEqual(self.target.read_text(), "7")
        self.assertEqual(self.ws.rollback(d)["digest"], d)
        self.assertEqual(self.ws.apply(d)["phase"], "rolled_back")
        self.assertNotEqual(self.propose(), d)
        with self.assertRaises(ValueError):
            self.ws.apply(d)

    def test_newer_version_wins(self):
        d = self.propose()
        self.target.write_text("user")
        self.assertEqual(self.ws.apply(d)["phase"], "conflict")
        self.assertEqual(self.ws.rollback(d)["phase"], "conflict")
        self.assertEqual(self.target.read_text(), "user")

    def test_scope_binding(self):
        with self.assertRaises(ValueError):
            recovery.Workspace(self.root, self.state, [PATHS[0]])
        self.root.rename(self.root.parent / "previous")
        setup(self.root.parent)
        with self.assertRaises(ValueError):
            open_project(self.root)
        with self.assertRaises(ValueError):
            self.ws.read()

    def test_unsafe_names_and_metadata(self):
        for name in ("../out", "./x", ".git/config", "a//b", "a/../b", "/tmp/x", "x\\y", ".env"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                recovery.Workspace(self.root, self.state, [name])
        with self.assertRaises(ValueError):
            recovery.Workspace(self.root, self.state, [PATHS[0], PATHS[0].upper()])
        with self.assertRaises(ValueError):
            recovery.Workspace(self.root, self.root / "state", PATHS)
        with self.assertRaises(ValueError):
            recovery.Workspace(self.root / ".git", self.state, PATHS)
        other = self.root.parent / "repo"
        other.mkdir()
        (other / ".git").touch()
        with self.assertRaises(ValueError):
            recovery.Workspace(self.root, other / "job", PATHS)
        self.state.chmod(0o755)
        with self.assertRaises(ValueError):
            self.ws.reconcile()

    def test_linked_target_and_replaced_parent(self):
        d = self.propose()
        self.target.unlink()
        self.target.symlink_to(self.caller)
        with self.assertRaises(OSError):
            self.ws.apply(d)
        self.target.unlink()
        os.link(self.caller, self.target)
        with self.assertRaises(ValueError):
            self.ws.apply(d)
        self.target.unlink()
        self.target.write_text("7")
        parent = self.target.parent
        parent.rename(self.root / "old")
        parent.symlink_to(self.root / "old")
        with self.assertRaises(OSError):
            self.ws.apply(d)
        self.assertEqual(self.caller.read_text(), "fixed")

    def test_tampered_journal(self):
        d = self.propose()
        path = self.state / "recovery.json"
        data = json.loads(path.read_text())
        data["record"]["text"] = "modified"
        path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            self.ws.apply(d)

    def test_backdated_access_time(self):
        st = self.target.stat()
        os.utime(self.target, ns=(1, st.st_mtime_ns))
        self.assertEqual(self.ws.read()[PATHS[0]], "7")
        self.assertEqual(self.ws.apply(self.propose())["phase"], "applied")

    def test_interrupted_before_exchange(self):
        d = self.propose()
        with patch.object(recovery, "_exchange", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                self.ws.apply(d)
        ws = open_project(self.root)
        self.assertEqual(ws.reconcile()["phase"], "proposed")
        self.assertEqual(self.target.read_text(), "7")
        self.assertEqual(ws.apply(d)["phase"], "applied")
        self.assertEqual(ws.verify()["phase"], "verified")
        self.assertEqual(ws.rollback(d)["phase"], "verified")

    def test_race_during_swap(self):
        original = recovery._exchange

        def race(*args):
            if self.target.read_text() == "7":
                self.target.write_text("user")
            original(*args)

        d = self.propose()
        with patch.object(recovery, "_exchange", race):
            self.assertEqual(self.ws.apply(d)["phase"], "conflict")
        self.assertEqual(self.target.read_text(), "user")
        self.assertEqual(self.ws.verify()["phase"], "conflict")

    def test_open_writer_after_swap(self):
        d = self.propose()
        with self.target.open("a") as stream:
            self.ws.apply(d)
            stream.write("user")
        self.assertEqual(self.ws.verify()["phase"], "conflict")
        self.assertEqual(next(self.state.glob("image-*")).read_text(), "7user")

    def test_revalidate_after_verification(self):
        d = self.propose()
        self.ws.apply(d)
        self.assertEqual(self.ws.verify()["phase"], "verified")
        self.caller.write_text("updated")
        self.assertEqual(open_project(self.root).reconcile()["phase"], "conflict")
        self.assertEqual(self.ws.verify()["phase"], "conflict")
        with self.assertRaises(ValueError):
            self.propose("0007")

    def test_concurrent_verification(self):
        self.ws.apply(self.propose())
        original = recovery._passes

        def race(text, rule):
            self.caller.write_text("new")
            return original(text, rule)

        with patch.object(recovery, "_passes", race):
            with self.assertRaises(ValueError):
                self.ws.verify()
        self.assertEqual(self.ws.reconcile()["phase"], "conflict")

    def test_bounded_history(self):
        for n in range(25):
            text = f"{n:04}"
            checks = [dict(id="digits", path=PATHS[0], exact=text)]
            self.ws.apply(self.propose(text, checks))
            self.assertEqual(self.ws.verify()["phase"], "verified")
            self.assertEqual(os.listdir(self.state), ["recovery.json"])
        self.assertEqual(self.ws.reconcile()["last_verified"]["snapshot"], self.ws.snapshot())

    def test_declarative_checks_never_execute(self):
        sentinel = self.root / "absent"
        candidate = f'open({str(sentinel)!r}, "w").close()'
        rules = [dict(path=PATHS[0], id="parse", python_syntax=True),
                 dict(path=PATHS[0], id="digest", sha256=recovery._hash(candidate))]
        self.ws.apply(self.propose(candidate, rules))
        self.assertEqual(self.ws.verify()["phase"], "verified")
        self.assertFalse(sentinel.exists())
        self.ws.apply(self.propose("if :", rules))
        self.assertEqual(self.ws.verify()["failed"], ["parse", "digest"])
        self.assertFalse(sentinel.exists())

    def test_json_and_rejected_commands(self):
        rules = [dict(id="record", path=PATHS[0], json={"x": 1})]
        self.ws.apply(self.propose('{"x": 1}', rules))
        self.assertEqual(self.ws.verify()["phase"], "verified")
        self.ws.apply(self.propose('{"x": 0, "x": 1}', rules))
        self.assertEqual(self.ws.verify()["phase"], "failed")
        for checks in ([], [CHECKS[-1]], CHECKS*2,
                       [dict(id="run", path=PATHS[0], command="not allowed")]):
            with self.assertRaises(ValueError):
                self.propose(checks=checks)
