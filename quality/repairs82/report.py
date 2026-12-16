"""Summarize only previously reviewed, synthetic inputs. Never publish replies."""
import csv
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from .cases import BANK
from .score import assess, score
from .stalls import STALLS
from .trial import inject, submit


def require(value):
    if not value:
        raise ValueError("Inspect private trial evidence")


def replay(root, name, record, project, *, stalled=False):
    seed = BANK[name][1]
    q, key = submit(project, name, 0, 512 if stalled else None)
    if stalled:
        require(inject(q,key,STALLS[name][1])["failed"] == {"repair":["example"]})
    require(inject(q,key,seed)["failed"] == {"repair":["example"]})
    source = (root/(name+"-512")/"proposal").read_text()
    result = inject(q,key,source)
    require(result["usage"][-1].get("repeat_thinking" if stalled else "repair_thinking")==512)
    require((result["status"]=="complete")==record["512"]["verified"])
    require((project/"project/answer.py").read_text() == (source if record["512"]["verified"] else "\n"))


def higher(root, first):
    results = {}
    for name, pair in first.items():
        if not pair["512"]["repeat"]:
            continue
        before = (root/"pairs"/(name+"-512")/"proposal").read_text()
        results[name] = {}
        for b in (512,1024):
            folder = root/"higher"/f"{name}-{b}"
            stats = json.loads((folder/"stats.json").read_text())
            require(stats["budget"] == b and stats["enabled"] and stats["reasoning"])
            verdict = assess(name, (folder/"proposal").read_text(), before)
            results[name][str(b)] = dict(**verdict, seconds=stats["elapsed"])
    return results


def summarize(data):
    return {b: dict(verified=sum(pair[b]["verified"] for pair in data.values()),
                    seconds=round(sum(pair[b]["seconds"] for pair in data.values()),3),
                    regressions=sum(pair[b]["lost"] for pair in data.values()),
                    delivery_errors=sum(pair[b]["delivery"] for pair in data.values()))
            for b in next(iter(data.values()))}


def report(root):
    first = score(root/"pairs")
    require(first == json.loads((root/"pairs/scores.json").read_text()))
    retry = score(root/"retry",root/"pairs")
    more = higher(root,first)
    with tempfile.TemporaryDirectory() as temp:
        for name, record in first.items():
            replay(root/"pairs", name, record, Path(temp)/name)
        with patch.dict(BANK, {name:entry for name,(entry,_) in STALLS.items()}, clear=True):
            stalls = score(root/"stalled")
            for name, record in stalls.items():
                replay(root/"stalled", name, record, Path(temp)/name, stalled=True)
    with (root/"guard.csv").open() as f:
        guard = list(csv.DictReader(f))
    low = min(int(r["available_MiB"]) for r in guard)
    peak = max(float(r["max_C"]) for r in guard)
    require(low>=1200 and peak<75 and (root/"exit").read_text().strip()=="0")
    studies = dict(first=first, retry=retry, forced=stalls, higher=more)
    confirmation = json.loads((root/"confirmed.json").read_text())
    require(confirmation["status"]=="complete" and confirmation["reasoning"])
    return dict(confirmed=confirmation, peak_C=peak, minimum_MiB=low,
                results={key:summarize(data) for key,data in studies.items()}, studies=studies)


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
