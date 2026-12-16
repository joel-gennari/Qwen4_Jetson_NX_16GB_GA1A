"""Compare one more Off call with one escalation on the same rejected source."""
import argparse
import json
import os
from pathlib import Path
import time

from ga1a_worker import engine, retry
from quality.freight80.faults import Inject
from quality.freight80.verify import verify
from .trial import ORDER, Record, rejected, seed, setup


def read_job(folder):
    path, = (folder / "queue").glob("*.job")
    return json.loads(path.read_text())["job"]


def eligible(folder):
    job = read_job(folder)
    if job["status"] == "complete":
        return False
    decision = retry.decide(job["ledger"], "rules", evidence=job["scope"])
    return decision["reason"] == "repeated_check" and "rejected" in job


def prepare(folder, name, source, budget):
    queue, key = setup(folder, 0, budget or None)
    candidates = [seed(name), source] if budget else [source]
    for proposal in candidates:
        engine.serve(queue, Inject(proposal), once=True, verifier=verify)
        state = engine.control(queue, key, "status")
        if state["status"] != "queued" or not state["failed"].get("rules"):
            raise ValueError("Unexpected replay condition")
    with queue.locked() as fd:
        job = queue.load(fd, key)
        step, escalate = engine._ready(job)
        if not step or escalate != bool(budget):
            raise ValueError("Unexpected policy decision")
        messages = engine._messages(job, step, queue.workspace(job).read())
    return queue, key, messages


def measure(folder, name, prepared, budget, model):
    queue, key, _ = prepared
    model.calls.clear()
    start = time.monotonic()
    engine.serve(queue, model, once=True, verifier=verify)
    result = engine.control(queue, key, "status")
    if budget and result["status"] == "queued":
        # No remaining attempts permitted by the repeat policy.
        with queue.locked() as fd:
            if engine._ready(queue.load(fd, key))[0]:
                raise ValueError("Unexpected extra reservation")
        engine.serve(queue, model, once=True, verifier=verify)
        result = engine.control(queue, key, "status")
    if (len(model.calls) != 1 or model.calls[0]["budget"] != budget
            or result["status"] not in ("complete", "blocked", "queued")
            or (budget and result["usage"][-1].get("repeat_thinking") != budget)):
        raise RuntimeError("Check dispatch")
    print(json.dumps(dict(job=folder.name, status=result["status"], calls=model.calls,
                          failures=result["failed"], stops=result["stops"],
                          elapsed=round(time.monotonic()-start, 3))), flush=True)
    return result["status"] == "complete"


def compare(root, pairs, model, *, dry=False):
    for i, name in enumerate(ORDER):
        previous = pairs / f"{name}-0"
        if not eligible(previous):
            continue
        source = rejected(previous)
        jobs = {}
        for budget in ((0, 512) if i % 2 == 0 else (512, 0)):
            folder = root / f"{name}-{budget}"
            jobs[budget] = folder, prepare(folder, name, source, budget)
        if jobs[0][1][2] != jobs[512][1][2]:
            raise ValueError("Different model messages")
        if dry:
            print(name, "matched")
            continue
        for budget, (folder, prepared) in jobs.items():
            passed = measure(folder, name, prepared, budget, model)
            if budget == 512 and name == "chain_push" and not passed:
                extra = root / f"{name}-1536"
                final = prepare(extra, name, source, 1536)
                if final[2] != prepared[2]:
                    raise ValueError("Different escalation message")
                measure(extra, name, final, 1536, model)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("pairs", type=Path)
    parser.add_argument("port", type=int)
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    directory = args.directory.resolve()
    if Path.cwd().resolve() in (directory, *directory.parents):
        raise ValueError("Choose a fresh private folder")
    directory.mkdir(mode=0o700)
    compare(directory, args.pairs, Record(args.port), dry=args.dry)
