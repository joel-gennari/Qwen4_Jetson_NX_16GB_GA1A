"""Real process interruption in a disposable synthetic project. No project code execution."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from ga1a_worker import recovery

PATHS = ["src/tag.txt", "caller.txt"]
CHECKS = [dict(id="local", path=PATHS[0], contains="7"),
          dict(id="regression", path=PATHS[0], exact="007"),
          dict(id="caller", path=PATHS[1], exact="fixed")]


def open_project(root):
    return recovery.Workspace(root, root.parent / "journal", PATHS)


def crash(root, digest, operation):
    run = subprocess.run([sys.executable, "-B", "-m", "quality.recovery67.check",
                          str(root), digest, operation], timeout=12)
    if run.returncode != 79:
        raise RuntimeError("Interruption did not occur")


def child(root, digest, operation):
    original = recovery._exchange

    def interrupt(*args):
        original(*args)
        os._exit(79)

    recovery._exchange = interrupt
    workspace = open_project(Path(root))
    if operation == "apply":
        workspace.apply(digest)
    elif operation == "rollback":
        workspace.rollback(digest)


def setup(tmp):
    root = Path(tmp) / "project"
    (root / "src").mkdir(parents=True)
    (root / ".git").mkdir()
    (root / PATHS[0]).write_text("7")
    (root / PATHS[1]).write_text("fixed")
    return root


def check():
    result = {}
    for kind in ("normal", "interrupted"):
        with TemporaryDirectory() as tmp:
            root = setup(tmp)
            ws = open_project(root)
            path = root / PATHS[0]
            d = ws.propose(PATHS[0], "007", expected=ws.snapshot(), checks=CHECKS)
            if kind == "normal":
                ws.apply(d)
            else:
                crash(root, d, "apply")
            inode = path.stat().st_ino
            ws = open_project(root)
            if ws.reconcile()["phase"] != "applied" or ws.apply(d)["phase"] != "applied":
                raise AssertionError("Could not reconcile unconfirmed edit")
            verified = ws.verify()
            if verified["phase"] != "verified" or path.stat().st_ino != inode:
                raise AssertionError("Missing or duplicated edit")
            result[kind] = dict(verified=True, duplicate_edits=0)
            if kind == "normal":
                continue
            regression = ws.propose(PATHS[0], "07", expected=ws.snapshot(), checks=CHECKS)
            ws.apply(regression)
            failed = ws.verify()
            if failed["phase"] != "failed" or failed["failed"] != ["regression"]:
                raise AssertionError("Missed regression")
            crash(root, regression, "rollback")
            ws = open_project(root)
            if (ws.reconcile()["phase"] != "rolled_back" or path.stat().st_ino != inode
                    or ws.reconcile()["last_verified"] != verified["last_verified"]):
                raise AssertionError("Restore changed the last verified file")
            result["regression"] = dict(local_passed=True, regression_failed=True, restored=True)
            concurrent = ws.propose(PATHS[0], "17", expected=ws.snapshot(), checks=CHECKS)
            crash(root, concurrent, "apply")
            path.write_text("manual")
            ws = open_project(root)
            if (ws.rollback(concurrent)["phase"] != "conflict" or path.read_text() != "manual"
                    or (root / PATHS[1]).read_text() != "fixed"):
                raise AssertionError("Loss of manual edit")
            result["concurrent"] = dict(conflict=True, user_edit_preserved=True)
    return result


if __name__ == "__main__":
    if len(sys.argv) == 4:
        child(*sys.argv[1:])
    else:
        print(json.dumps(check(), indent=2))
