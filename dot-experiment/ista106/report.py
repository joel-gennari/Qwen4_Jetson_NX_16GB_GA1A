"""Require exact output and sentinel coverage, then confirm the seed-one winner."""
import csv
import json
from pathlib import Path
from statistics import median
import sys

from bundle import MODES

MATRICES = 16
PARITY = 8192*5*MATRICES*len(MODES)
ZEROS = 6*5*MATRICES*len(MODES)


def guards(layout):
    return (32+(55 if layout == 2 else 0))*MATRICES*(1+len(MODES))


def score(raw):
    lines = iter(raw.splitlines())
    times = []
    for seed in range(2):
        for layout in range(3):
            if next(lines, "") != f"parity {seed} {layout} {PARITY} {guards(layout)} {ZEROS}":
                raise ValueError("Incomplete parity, sentinel or zero-sign check")
            if layout != 1:
                continue
            samples = []
            for r in range(24):
                fields = next(lines, "").split()
                if fields[:3] != ["timing", str(seed), str(r)]:
                    raise ValueError("Incomplete timing")
                row = list(map(int, fields[3:]))
                if len(row) != 1+len(MODES) or min(row) <= 0:
                    raise ValueError("Invalid timing")
                samples.append(row)
            times.append(list(map(median, zip(*samples))))
    if list(lines) != ["complete"]:
        raise ValueError("Missing clean exit")
    return times


def select(times):
    best = min(range(1, len(MODES)+1), key=times[0].__getitem__)
    return best if all(t[best]*10 <= t[0]*9 for t in times) else 0


def report(root):
    if (root/"exit").read_text().strip() != "0":
        raise ValueError("Failed trial")
    telemetry = {}
    for name in ("build", "probe"):
        samples = list(csv.DictReader((root/f"{name}.csv").read_text().splitlines()))
        if not samples or any(int(r["available_MiB"]) < 1200 or not 0 < float(r["max_C"]) < 75 for r in samples):
            raise ValueError("Guard failure")
        telemetry[name] = dict(min_MiB=min(int(r["available_MiB"]) for r in samples),
                               max_C=max(float(r["max_C"]) for r in samples))
    times = score((root/"probe.txt").read_text())
    best = select(times)
    return dict(comparisons=6*PARITY, zero_cases=6*ZEROS, guard_cells=2*sum(map(guards, range(3))),
                matrices=MATRICES, mode=best, settings=MODES[best-1] if best else None,
                telemetry=telemetry, median_ns=times,
                savings_pct=[round(100*(1-t[best]/t[0]), 3) for t in times])


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1])), indent=2))
