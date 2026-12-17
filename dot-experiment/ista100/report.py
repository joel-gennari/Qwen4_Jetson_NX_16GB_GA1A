"""Select only a bit-identical winner that confirms on the second seed."""
import csv
import json
from pathlib import Path
from statistics import median
import sys

from bundle import MODES

COUNT = 512*40*len(MODES)


def score(raw):
    lines = iter(raw.splitlines())
    times = {}
    for seed in (0, 1):
        for ids in (0, 8, 24, 40):
            if next(lines, "") != f"parity xs_glu {seed} {ids} {COUNT}":
                raise ValueError("Incomplete gate/up parity")
            if ids < 24:
                continue
            samples = []
            for sample in range(24):
                parts = next(lines, "").split()
                if parts[:5] != ["timing", "xs_glu", str(seed), str(ids), str(sample)]:
                    raise ValueError("Missing gate/up timing")
                row = list(map(int, parts[5:]))
                if len(row) != len(MODES)+1 or min(row) <= 0:
                    raise ValueError("Invalid graph durations")
                samples.append(row)
            times[seed, ids] = list(map(median, zip(*samples)))
    if list(lines) != ["complete"]:
        raise ValueError("Unclean replay")
    return times


def select(times):
    def eligible(s, m):
        mixed, distinct = times[s, 24], times[s, 40]
        return mixed[m]*10 <= mixed[0]*9 and distinct[m] <= distinct[0]
    candidates = [m for m in range(1, len(MODES)+1) if eligible(0, m)]
    if not candidates:
        return 0
    best = min(candidates, key=times[0, 24].__getitem__)
    return best if eligible(1, best) else 0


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
    winner = select(times)
    return dict(comparisons=COUNT*8, mode=winner, settings=MODES[winner-1] if winner else None,
                telemetry=telemetry, median_ns={f"{s}_{ids}": t for (s, ids), t in times.items()})


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1])), indent=2))
