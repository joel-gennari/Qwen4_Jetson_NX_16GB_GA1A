"""Reduce local counters to synthetic verdicts only. Do not include file contents."""
import csv
import json
from pathlib import Path
import sys

from .trial import ORDER
from .replay import read_job, eligible


def require(condition):
    if not condition:
        raise ValueError("Inspect private study inputs")


def phase(root, label, names):
    rows = [json.loads(line) for line in (root / (label+".jsonl")).read_text().splitlines()]
    require(sorted(r["job"] for r in rows) == sorted(names))
    results = {}
    for row in rows:
        name = row["job"]
        path = root / label / name
        job = read_job(path)
        calls = row["calls"]
        observed = [c["budget"] for c in calls]
        require(observed == names[name])
        require(all(bool(c["budget"]) == c["enabled"] == c["reasoning"] for c in calls))
        require(job["status"] == row["status"] and job["status"] in ("queued","blocked","complete"))
        passed = job["status"] == "complete"
        source = (path / "game/rules.js").read_bytes()
        if passed:
            checked = root / "reviewed" / label / name
            require(source == (checked / "rules.js").read_bytes())
            require("16 holdout checks passed" in (checked / "edges.log").read_text())
            log = (checked / "accept.log").read_text()
            require("actions: 41240," in log and "reviewed repair [ 4, 5, 13, 9 ]" in log)
        else:
            require(source == b"\n")
        record = dict(verified=passed, budgets=observed, elapsed_s=row["elapsed"])
        if not passed:
            record.update(failed=job["failed"]["rules"])
        if label == "confirm":
            record["reservations"] = len(job["ledger"]["attempts"])
            record["escalations"] = [r["repeat_thinking"] for r in job["usage"] if "repeat_thinking" in r]
        results[name] = record
    return results


def report(root):
    names = {f"{name}-{b}":[b] for name in ORDER for b in (0,512)}
    first = phase(root, "pairs", names)
    repeat = {f"{name}-{b}":[b] for name in ORDER
              if eligible(root / "pairs" / (name+"-0")) for b in (0,512)}
    if (root / "replay/chain_push-1536").exists():
        repeat["chain_push-1536"] = [1536]
    retry = phase(root, "replay", repeat)
    confirmation = phase(root, "confirm", {"chain_push":[0,512]})
    with (root / "guard.csv").open() as stream:
        samples = list(csv.DictReader(stream))
    peak = max(float(s["max_C"]) for s in samples)
    low = min(int(s["available_MiB"]) for s in samples)
    require(peak < 75 and low >= 1200 and (root / "exit").read_text().strip() == "0")
    return dict(first=first, replay=retry, confirmation=confirmation,
                peak_C=peak, minimum_MiB=low, reasoning_flags_matched=True)


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
