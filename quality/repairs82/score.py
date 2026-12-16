"""Score only manually reviewed synthetic proposals in the restricted Mac grader."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from .stalls import STALLS

from quality.grade import grade
from .cases import BANK


def assess(name, source, previous):
    spec, seed, cases = BANK[name]
    before = grade(name, seed, cases)
    if before[0] == "pass" or "pass" not in before:
        raise ValueError("Unqualified seed")
    delivery = not source.strip() or source.lstrip().startswith(("```", "~~~")) or (
        source.strip().splitlines()[0].rstrip(":") == "answer.py")
    scores = ["delivery"]*len(cases) if delivery else grade(name, source, cases)
    delivery = delivery or scores[0] in {"parse","signature","unsupported"}
    failed = [i for i, s in enumerate(scores) if s != "pass"]
    duplicate = source == previous
    return dict(verified=not failed, public_pass=0 not in failed,
                lost=0 if delivery else sum(before[i]=="pass" for i in failed),
                duplicate=duplicate, delivery=delivery,
                repeat=not (delivery or duplicate) and 0 in failed,
                failures=len(failed))


def score(root, prior=None):
    output = {}
    for name, (_, seed, _) in BANK.items():
        if prior is not None:
            if not json.loads((prior / "scores.json").read_text())[name]["0"]["repeat"]:
                continue
            seed = (prior / (name+"-0") / "proposal").read_text()
        rows = {}
        for budget in (0, 512):
            folder = root / f"{name}-{budget}"
            proposal = (folder / "proposal").read_text()
            stats = json.loads((folder / "stats.json").read_text())
            if (stats["name"]!=name or stats["budget"]!=budget or
                    stats["enabled"] != bool(budget) or stats["reasoning"]!=bool(budget)):
                raise ValueError("Check actual thinking signal")
            rows[str(budget)] = dict(**assess(name, proposal, seed), seconds=stats["elapsed"])
        output[name] = rows
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reviewed",type=Path)
    parser.add_argument("--prior",type=Path)
    parser.add_argument("--stalled",action="store_true")
    args = parser.parse_args()
    bank = {name:entry for name,(entry,_) in STALLS.items()} if args.stalled else BANK.copy()
    with patch.dict(BANK, bank, clear=True):
        data = score(args.reviewed, args.prior)
    (args.reviewed/"scores.json").write_text(json.dumps(data, indent=2)+"\n")
    for name, rows in data.items():
        print(name, *(("pass" if r["verified"] else "failed", r["lost"], r["repeat"]) for r in rows.values()))
