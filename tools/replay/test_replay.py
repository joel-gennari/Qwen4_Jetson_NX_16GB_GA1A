"""Exercise real Git hooks in an isolated home with a fictional session."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import replay


class ReplayTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.repo = self.home / "checkout"
        self.repo.mkdir()
        self.thread = "a" * 32
        self.env = dict(HOME=str(self.home), PATH=os.environ["PATH"], CODEX_THREAD_ID=self.thread,
                        GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
        launcher = self.home / ".local/bin/qwen-replay"
        launcher.parent.mkdir(parents=True)
        launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" -I -B "{replay.__file__}" "$@"\n')
        launcher.chmod(0o700)
        self.cli = str(launcher)
        self.db = self.home / ".local/share/qwen4/replay/requests.sqlite3"
        self.path = self.home / f".codex/sessions/2026/01/01/rollout-now-{self.thread}.jsonl"
        self.path.parent.mkdir(parents=True)
        self.cmd("git", "init", "-q", "-b", "main")
        self.cmd("git", "config", "user.name", "Fixture")
        self.cmd("git", "config", "user.email", "test@example.invalid")
        self.base = self.commit()
        self.cmd(self.cli, "enroll")
        self.session(["original request", "unrelated question", "amendment"])

    def cmd(self, *args, fail=False):
        proc = subprocess.run(args, env=self.env, cwd=self.repo, text=True, capture_output=True)
        self.assertEqual(proc.returncode != 0, fail, proc.stderr)
        self.assertNotIn("amendment", proc.stdout + proc.stderr)
        return proc.stdout.strip()

    def commit(self):
        self.cmd("git", "commit", "-qm", "fixture", "--allow-empty")
        return self.cmd("git", "rev-parse", "HEAD")

    def session(self, texts, closed=False, cwd=None):
        rows = [dict(type="session_meta", payload=dict(id=self.thread, cwd=str(cwd or self.repo)))]
        for i, text in enumerate(texts):
            turn = str(i)
            events = [dict(type="task_started", turn_id=turn)]
            for j, msg in enumerate(text if isinstance(text, list) else [text]):
                item = dict(type="UserMessage", id=str(j), content=[dict(type="text", text=msg)])
                events.append(dict(type="item_completed", turn_id=turn, thread_id=self.thread, item=item))
            events.append(dict(type="item_completed", item=dict(type="AgentMessage", text="private reply")))
            if i + 1 < len(texts) or closed:
                events.append(dict(type="task_complete"))
            rows.extend(dict(type="event_msg", payload=event) for event in events)
        self.path.write_text("".join(json.dumps(r) + "\n" for r in rows))

    def records(self):
        key = (self.home / ".config/qwen4/replay.key").read_bytes()
        cipher = replay.AESGCM(replay.tag(key, "replay-v1"))
        with sqlite3.connect(self.db) as conn:
            rows = conn.execute("SELECT repo, revision, sealed FROM receipts").fetchall()
        conn.close()
        return [replay.unpack(cipher, repo + revision, data) for repo, revision, data in rows]

    def test_hook_followups_and_removal(self):
        self.assertEqual(self.records(), [])
        first = self.commit()
        self.assertIn("messages=1", self.cmd(self.cli, "check", first))
        for _ in range(2):
            self.cmd(self.cli, "link", first, "--turns", "3", "1")
        record, = self.records()
        self.assertEqual(record["parent"], self.base)
        self.assertEqual([m["text"] for m in record["messages"]], [["original request"], ["amendment"]])
        self.assertNotIn(b"amendment", self.db.read_bytes())
        self.assertNotIn(first.encode(), self.db.read_bytes())
        self.assertEqual(self.db.stat().st_mode & 0o777, 0o600)
        second = self.commit()
        self.cmd(self.cli, "link", first, fail=True)
        self.assertEqual({r["commit"] for r in self.records()}, {first, second})
        self.cmd(self.cli, "forget", first)
        self.cmd(self.cli, "check", first, fail=True)
        self.assertEqual(len(self.records()), 1)

    def test_no_commit_and_skip(self):
        self.session(["question"], closed=True)
        self.commit()
        self.session(["[no-replay] private"])
        self.commit()
        self.session(["token=" + "x" * 18])
        self.commit()
        self.session(["another"], cwd=self.home)
        self.commit()
        self.session(["another"])
        self.env["QWEN_REPLAY_SKIP"] = "1"
        self.commit()
        self.env.pop("QWEN_REPLAY_SKIP")
        self.env.pop("CODEX_THREAD_ID")
        self.commit()
        self.assertEqual(self.records(), [])

    def test_integrity_and_scope(self):
        self.session([["first", "second"]])
        sha = self.commit()
        self.assertIn("messages=2", self.cmd(self.cli, "check", sha))
        self.assertNotIn("private reply", str(self.records()))
        with sqlite3.connect(self.db) as conn:
            conn.execute("UPDATE receipts SET sealed=zeroblob(64)")
        conn.close()
        self.cmd(self.cli, "check", sha, fail=True)
        self.cmd(self.cli, "link", sha, fail=True)
        self.db.chmod(0o644)
        self.cmd(self.cli, "status", fail=True)

    def test_other_hook_stays_intact(self):
        hook = self.repo / ".git/hooks/post-commit"
        hook.write_text("# existing")
        self.cmd(self.cli, "enroll", fail=True)
        self.assertEqual(hook.read_text(), "# existing")

    def test_cross_project_requires_explicit_enrollment_and_link(self):
        other = self.home / "other"
        other.mkdir()
        self.cmd("git", "-C", str(other), "init", "-q", "-b", "main")
        self.session(["cross project"], cwd=other)
        sha = self.commit()
        self.assertEqual(self.records(), [])
        self.cmd(self.cli, "link", sha, "--also", fail=True)
        original = self.repo
        self.repo = other
        self.cmd(self.cli, "status", fail=True)
        self.cmd(self.cli, "enroll")
        self.repo = original
        self.cmd(self.cli, "link", sha, fail=True)
        self.cmd(self.cli, "link", sha, "--also")
        self.assertEqual(len(self.records()), 1)

    def test_pause_and_malformed_session_do_not_block_commit(self):
        pause = self.db.parent / "paused"
        pause.touch()
        self.commit()
        pause.unlink()
        self.path.write_text("invalid")
        self.commit()
        self.assertEqual(self.records(), [])
