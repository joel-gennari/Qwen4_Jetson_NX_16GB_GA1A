"""One controlled proposal at a time. Use only private disposable synthetic jobs."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import time

from ga1a_worker import engine, jobs, provider
from quality.freight80.faults import CASES, Inject
from quality.freight80.task import plan
from quality.freight80.verify import verify

CONTROL = Path(__file__).resolve().parents[2] / "examples/lunar-freight/rules.js"
FAULTS = dict((name, (a, b)) for name, a, b in CASES)
FAULTS.update({
    "wall": ("if (s.walls.indexOf(target) !== -1) return s;", ""),
    "push_wall": ("if (s.walls.indexOf(dest) !== -1) return s;", ""),
    "mutation": ("var newCrates = s.crates.slice();", "var newCrates = s.crates;"),
    "direction": ("dir === 'up') dy = -1", "dir === 'up') dy = 1"),
    "partial_win": ("newState.won = false;", "newState.won = true;"),
    "unknown": ("else return s;", "else dy = 1;"),
})
ORDER = ("chain_push", "wall", "push_wall", "mutation", "direction", "partial_win", "unknown",
         "move_count", "after_win")


def seed(name):
    old, new = FAULTS[name]
    code = CONTROL.read_text()
    if code.count(old) != 1:
        raise ValueError("Unexpected rules file")
    return code.replace(old, new)


class Record(provider.LocalModel):
    """Keep the reasoning presence bit only. Never store a response trace."""

    def __init__(self, port):
        super().__init__(port)
        self.calls = []

    def request(self, path, data=None, **kwargs):
        response = super().request(path, data, **kwargs)
        if path == provider.PATH:
            body = json.loads(data)
            msg = response["choices"][0]["message"]
            self.calls.append(dict(budget=body.get("reasoning_budget_tokens", 0),
                                   enabled=body["chat_template_kwargs"]["enable_thinking"],
                                   reasoning=bool(msg.get("reasoning_content") or msg.get("reasoning"))))
        return response


def setup(folder, thinking, repeat=None):
    spec = plan()
    step, = [s for s in spec["steps"] if s["id"] == "rules"]
    if repeat is not None:
        step["repeat_thinking"] = repeat
    elif thinking == 0:
        step["repair_thinking"] = 0  # Preserve the original Off control.
    spec.update(steps=[step], integration=step["checks"], max_attempts=4,
                max_retries=3, thinking=thinking)
    folder.mkdir(mode=0o700)
    project = folder / "game"
    project.mkdir()
    (project / "rules.js").write_text("\n")
    queue = jobs.Queue(folder / "queue")
    key = queue.submit(project, spec, allow_read=True, allow_edits=True)["id"]
    return queue, key


def rejected(folder):
    job, = (folder / "queue").glob("*.job")
    return json.loads(job.read_text())["job"]["rejected"]["text"]


def run(folder, name, model, budget, *, repeat=None, replay=None):
    queue, key = setup(folder, budget, repeat)
    start = time.monotonic()

    def dispatch(sender):
        engine.serve(queue, sender, once=True, verifier=verify)
        return engine.control(queue, key, "status")

    status = dispatch(Inject(seed(name)))
    failures = status["failed"].get("rules")
    if status["status"] != "queued" or not failures or (folder/"game/rules.js").read_text() != "\n":
        raise ValueError("Seed not rejected")
    if replay:
        status = dispatch(Inject(rejected(replay)))
        if status["failed"].get("rules") != failures:
            raise ValueError("Expected same rule twice")
    model.calls.clear()
    if model.port:
        status = dispatch(model)
        if status["status"] == "queued" and repeat is not None:
            status = dispatch(model)
    stats = dict(job=folder.name, seed=failures, status=status["status"], failures=status["failed"],
                 stops=status["stops"], calls=model.calls, elapsed=round(time.monotonic()-start, 3))
    print(json.dumps(stats), flush=True)
    if status["status"] not in ("complete", "queued", "blocked") or (model.port and not model.calls):
        raise RuntimeError("Check provider")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("port", type=int)
    parser.add_argument("phase", choices=["check", "pairs"])
    args = parser.parse_args()
    os.umask(0o077)
    root = args.directory.resolve()
    if Path.cwd().resolve() in (root, *root.parents):
        raise ValueError("Choose a fresh private folder")
    root.mkdir(mode=0o700)
    model = Record(args.port if args.phase != "check" else 8094)
    if args.phase == "check":
        model.port = 0
        if verify("rules", {"rules.js": CONTROL.read_text()}):
            raise ValueError("Control failed")
    for i, name in enumerate(ORDER):
        budgets = (0,) if not model.port else ((0, 512) if i % 2 == 0 else (512, 0))
        for budget in budgets:
            run(root / f"{name}-{budget}", name, model, budget)


if __name__ == "__main__":
    main()
