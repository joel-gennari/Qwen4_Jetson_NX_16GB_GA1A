"""Inject three faulty proposals separately. Only repairs use live inference."""
import json
import os
from pathlib import Path
import sys

from ga1a_worker import engine, jobs, provider
from .task import plan
from .verify import verify

CASES = (
    ("move_count", "moves: s.moves + 1", "moves: s.moves + 2"),
    ("chain_push", "if (newCrates.indexOf(dest) !== -1) return s;", ""),
    ("after_win", "if (s.won) return s;", ""),
)


class Inject:
    """One local test proposal. Never request inference for the seeded fault."""

    def __init__(self, source):
        self.source = source

    def prepare(self, messages, **limits):
        return None

    def complete(self, prepared, cancelled):
        if cancelled():
            raise RuntimeError("Cancelled test")
        return self.source, {"wall_s": 0}


def study(directory, model, source):
    if verify("rules", {"rules.js": source}):
        raise ValueError("Control failed")
    spec = plan()
    step, = [s for s in spec["steps"] if s["id"] == "rules"]
    spec.update(steps=[step], integration=step["checks"], max_attempts=4, max_retries=3, thinking=0)
    for name, original, replacement in CASES:
        if source.count(original) != 1:
            raise ValueError("Different control source")
        broken = source.replace(original, replacement)
        root = directory / name
        root.mkdir()
        game = root / "game"
        game.mkdir()
        path = game / "rules.js"
        path.write_text("\n")
        queue = jobs.Queue(root / "queue")
        key = queue.submit(game, spec, allow_read=True, allow_edits=True)["id"]
        engine.serve(queue, Inject(broken), once=True, verifier=verify)
        status = engine.control(queue, key, "status")
        errors = status["failed"].get("rules", [])
        if (path.read_text() != "\n" or status["status"] != "queued" or
                len(errors) != 1 or not errors[0].startswith("rules_")):
            raise ValueError("Seeded proposal did not produce the expected rejection")
        if model is None:
            continue
        for _ in range(4):
            before = status["attempts"]
            engine.serve(queue, model, once=True, verifier=verify)
            status = engine.control(queue, key, "status")
            if status["status"] not in engine.RUNNABLE or before == status["attempts"]:
                break
        print(json.dumps(dict(case=name, rejection=errors, status=status["status"],
                              calls=status["attempts"]-1, stops=status["stops"],
                              identical_to_control=path.read_text() == source)), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    folder = Path(sys.argv[1]).resolve()
    if Path.cwd().resolve() in (folder, *folder.parents):
        raise ValueError("Use a fresh private folder")
    folder.mkdir(mode=0o700)
    control = Path(__file__).resolve().parents[2] / "examples/lunar-freight/rules.js"
    study(folder, provider.LocalModel(int(sys.argv[2])), control.read_text())
