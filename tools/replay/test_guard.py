"""Push to an isolated bare repository. All records and reports are fictional."""
from pathlib import Path
import subprocess
import sys
import unittest

import test_replay


class GuardTest(unittest.TestCase):
    cmd = test_replay.ReplayTest.cmd
    commit = test_replay.ReplayTest.commit
    session = test_replay.ReplayTest.session

    def setUp(self):
        test_replay.ReplayTest.setUp(self)
        self.remote = self.home / "remote.git"
        self.cmd("git", "init", "-q", "--bare", str(self.remote))
        self.cmd("git", "remote", "add", "origin", str(self.remote))
        guard = Path(__file__).with_name("guard.py").resolve()
        launcher = Path(self.cli)
        original = launcher.read_text()
        launcher.write_text(original.replace('exec ', f'''case "$1" in
    protect|workspace|guard-status|pre-push) exec "{sys.executable}" -I -B "{guard}" "$@" ;;
esac
exec '''))
        self.cmd(self.cli, "protect")
        self.cmd("git", "push", "origin", "main")
        self.phrase = "Keep the purple teapot on the top shelf until Friday"
        self.session([self.phrase])
        self.clean = self.commit()
        self.cmd("git", "push", "origin", "main")
        self.env.pop("CODEX_THREAD_ID")

    def add(self, path, body):
        (self.repo / path).write_text(body)
        self.cmd("git", "add", "--force", "--", path)
        return self.commit()

    def blocked(self, *refs):
        result = subprocess.run(["git", "push", "origin", *refs], env=self.env, cwd=self.repo,
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Replay privacy check", result.stderr)
        self.assertNotIn("teapot", result.stdout + result.stderr)
        self.assertEqual(self.cmd("git", "--git-dir", str(self.remote),
                                  "rev-parse", "refs/heads/main"), self.clean)
        return result.stderr

    def test_deleted_report_still_blocks(self):
        self.add("notes.md", "Example: PURPLE, teapot on the top\nshelf until Friday!")
        self.cmd("git", "rm", "notes.md")
        self.commit()
        self.assertIn("text overlap", self.blocked("main"))
        self.blocked("HEAD:refs/heads/another")

    def test_commit_and_tag(self):
        self.cmd("git", "tag", "-a", "label", "-m", self.phrase)
        self.assertIn("text overlap", self.blocked("label"))
        self.cmd("git", "commit", "--allow-empty", "-m", self.phrase)
        self.assertIn("text overlap", self.blocked("main", "label"))

    def test_workspace_and_copy(self):
        run = Path(self.cmd(self.cli, "workspace"))
        self.assertTrue(run.is_relative_to(self.db.parent / "analysis"))
        self.assertEqual(run.stat().st_mode & 0o777, 0o700)
        report = "An unusual sound happens only above the southern entrance after lunch"
        (run / "notes.md").write_text(report)
        self.add("example.py", "# " + report + "\n")
        self.assertIn("text overlap", self.blocked("main"))

    def test_private_path(self):
        self.add("replay-report.json", "{}")
        self.assertIn("private output path", self.blocked("main"))

    def test_binary_and_missing_key(self):
        self.add("export.txt", "db\0header")
        self.assertIn("binary", self.blocked("main"))
        (self.home / ".config/qwen4/replay.key").unlink()
        self.assertIn("unavailable", self.blocked("main"))

    def test_unknown_hook_and_unsafe_workspace(self):
        run = Path(self.cmd(self.cli, "workspace"))
        (run / "linked").symlink_to(self.home)
        self.commit()
        self.assertIn("unavailable", self.blocked("main"))
        (run / "linked").unlink()
        hook = self.repo / ".git/hooks/pre-push"
        hook.write_text("# existing")
        self.cmd(self.cli, "protect", fail=True)
        self.assertEqual(hook.read_text(), "# existing")

    def test_short_request_and_foreign_project(self):
        other = self.home / "second"
        other.mkdir()
        original = self.repo
        self.repo = other
        self.cmd("git", "init", "-q", "-b", "main")
        self.cmd("git", "config", "user.name", "Fixture")
        self.cmd("git", "config", "user.email", "test@example.invalid")
        self.commit()
        self.cmd(self.cli, "enroll")
        self.env["CODEX_THREAD_ID"] = self.thread
        self.session(["rearrange the lanterns"])
        self.commit()
        self.env.pop("CODEX_THREAD_ID")
        self.repo = original
        self.add("fixture.py", "task = 'Rearrange the lanterns.'")
        self.assertIn("text overlap", self.blocked("main"))

    def test_clean_branch_and_deletion(self):
        self.add("public.md", "Synthetic checks completed successfully.")
        self.cmd("git", "push", "origin", "HEAD:refs/heads/demo")
        self.cmd("git", "push", "origin", ":refs/heads/demo")
        self.assertEqual(self.cmd("git", "ls-remote", "origin", "refs/heads/demo"), "")

    def test_escaped_json_and_ref_name(self):
        self.commit()
        self.assertIn("private output path", self.blocked("HEAD:refs/heads/replay-analysis"))
        self.add("report.json", r'{"case":"Keep the purple teapot on the top\nshelf until Friday"}')
        self.assertIn("text overlap", self.blocked("main"))

    def test_renamed_key_does_not_print_secret(self):
        key = (self.home / ".config/qwen4/replay.key").read_bytes().hex()
        self.add("renamed.txt", key)
        output = self.blocked("main")
        self.assertIn("private identifier or key", output)
        self.assertNotIn(key, output)

    def test_email_and_personal_path_without_receipt(self):
        address = "sample" + "@rain.test"
        self.cmd("git", "tag", "-a", "contact", "-m", address)
        result = self.blocked("contact")
        self.assertIn("release privacy rule", result)
        self.assertNotIn(address, result)
        self.add("notes.md", "/Us" + "ers/fiction/Work")
        self.assertIn("release privacy rule", self.blocked("main"))

    def test_local_exclusion_in_commit_message(self):
        (self.home / ".config/qwen4/exclude-terms").write_text("fictional orchard")
        self.cmd("git", "commit", "--allow-empty", "-m", "Tasks for Fictional Orchard")
        self.assertIn("release privacy rule", self.blocked("main"))

    def test_distinctive_partial_quote_from_report(self):
        run = Path(self.cmd(self.cli, "workspace"))
        (run / "summary.txt").write_text(
            "Please ask the volunteer coordinator about the meeting place tomorrow")
        self.add("results.md", "Findings on the VOLUNTEER coordinator about the")
        self.assertIn("text overlap", self.blocked("main"))

    def test_reformatted_private_number(self):
        run = Path(self.cmd(self.cli, "workspace"))
        (run / "summary.txt").write_text("The fictional reference number is 000 321 987 654.")
        self.add("results.md", "Ref 000-321-987-654")
        self.assertIn("private number", self.blocked("main"))

    def test_grouped_measurement_is_not_two_words(self):
        run = Path(self.cmd(self.cli, "workspace"))
        (run / "summary.txt").write_text("Measure 42,000 monthly database operations from winter")
        self.add("public.md", "Budget 42,000 monthly database operations per environment")
        self.cmd("git", "push", "origin", "main")
