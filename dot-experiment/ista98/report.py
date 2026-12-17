"""Validate every parity count and timing before selecting on seed one."""
import csv
import json
from pathlib import Path
from statistics import median
import sys

from bundle import MODES


def score(raw):
    lines = iter(raw.splitlines())
    times = {}
    for seed in (0, 1):
        for ids in (0, 8, 24, 40):
            if next(lines, '') != f'parity iq3s {seed} {ids} {81920*len(MODES)}':
                raise ValueError('Incomplete parity')
            if ids < 24:
                continue
            rows = []
            for i in range(24):
                line = next(lines, '').split()
                if line[:5] != ['timing','iq3s',str(seed),str(ids),str(i)]:
                    raise ValueError('Missing timing')
                row = list(map(int, line[5:]))
                if len(row) != 1+len(MODES) or min(row) <= 0:
                    raise ValueError('Invalid timing')
                rows.append(row)
            times[seed, ids] = list(map(median, zip(*rows)))
    if list(lines) != ['complete']:
        raise ValueError('Incomplete replay')
    return times


def select(times):
    def eligible(s, m):
        mixed, distinct = times[s, 24], times[s, 40]
        return mixed[m] <= 0.90*mixed[0] and distinct[m] <= distinct[0]
    choices = [m for m in range(1, len(MODES)+1) if eligible(0, m)]
    if choices:
        best = min(choices, key=times[0, 24].__getitem__)
        if eligible(1, best):
            return best
    return 0


def report(root):
    if (root/'exit').read_text().strip() != '0':
        raise ValueError('Failed trial')
    telemetry = {}
    for name in ('build','probe'):
        rows = list(csv.DictReader((root/f'{name}.csv').read_text().splitlines()))
        low = min(int(r['available_MiB']) for r in rows)
        peak = max(float(r['max_C']) for r in rows)
        if low < 1200 or not 0 < peak < 75:
            raise ValueError('Guard failure')
        telemetry[name] = dict(min_MiB=low, max_C=peak)
    times = score((root/'probe.txt').read_text())
    winner = select(times)
    return dict(comparisons=81920*len(MODES)*8, mode=winner,
                settings=MODES[winner-1] if winner else None,
                telemetry=telemetry, median_ns={f'{s}_{ids}':t for (s,ids),t in times.items()})


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])), indent=2))
