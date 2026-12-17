"""Validate IQ3_S evidence before applying the frozen gate/up selection rule."""
import csv
import json
from pathlib import Path
import sys

from bundle import MODES
from ista100 import report as previous


def score(raw):
    # Accept only this round's operator label. The timing layout, output count
    # and mode order are identical to Round 100.
    if "xs_glu" in raw or MODES != previous.MODES:
        raise ValueError("Unexpected gate/up replay")
    return previous.score(raw.replace("iq3s_glu", "xs_glu"))


def report(root):
    if (root/"exit").read_text().strip() != "0":
        raise ValueError("Failed trial")
    telemetry = {}
    for name in ("build", "probe"):
        samples = list(csv.DictReader((root/f"{name}.csv").read_text().splitlines()))
        if not samples or any(int(r["available_MiB"]) < 1200 or not 0 < float(r["max_C"]) < 75
                              for r in samples):
            raise ValueError("Guard failure")
        telemetry[name] = dict(min_MiB=min(int(r["available_MiB"]) for r in samples),
                               max_C=max(float(r["max_C"]) for r in samples))
    times = score((root/"probe.txt").read_text())
    winner = previous.select(times)
    return dict(comparisons=previous.COUNT*8, mode=winner, settings=MODES[winner-1] if winner else None,
                telemetry=telemetry, median_ns={f"{s}_{ids}": t for (s, ids), t in times.items()})


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1])), indent=2))
