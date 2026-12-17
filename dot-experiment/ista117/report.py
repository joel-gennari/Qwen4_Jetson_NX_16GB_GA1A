"""Verify every parity row. Qualify a single setting across all three shapes."""
from pathlib import Path
import json
from statistics import median
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ista117.bundle import MODES, MATRICES, SHAPES
from jetson.ista99.report import guard


def score(raw):
    lines = iter(raw.splitlines())
    weighted = [[0]*(1+len(MODES)) for _ in range(2)]
    timings = []
    comparisons = 0
    for k, rows, count in SHAPES:
        if next(lines, '') != f'shape {k} {rows}':
            raise ValueError('Missing shape')
        times = []
        for seed in range(2):
            for layout, pad in enumerate((1, 0, 3)):
                n = MATRICES*len(MODES)*rows*5
                zeros = MATRICES*len(MODES)*6*5
                guards = MATRICES*(len(MODES)+1)*(32+5*pad)
                if next(lines, '') != f'parity {seed} {layout} {n} {guards} {zeros}':
                    raise ValueError('Missing parity or guard check')
                comparisons += n
                if layout != 1:
                    continue
                samples = []
                for r in range(24):
                    fields = next(lines, '').split()
                    if fields[:3] != ['timing', str(seed), str(r)]:
                        raise ValueError('Missing timing')
                    row = list(map(int, fields[3:]))
                    if len(row) != len(MODES)+1 or min(row) <= 0:
                        raise ValueError('Invalid timing')
                    samples.append(row)
                times.append(list(map(median,zip(*samples))))
                for i, value in enumerate(times[-1]):
                    weighted[seed][i] += count * value
        timings.append(dict(k=k, rows=rows, count=count, median_ns=times))
    if list(lines) != ['complete']:
        raise ValueError('Incomplete replay')
    best = min(range(1,len(MODES)+1), key=weighted[0].__getitem__)
    passed = (all(t[best]*10 <= 9*t[0] for t in weighted) and
              all(t[best] <= t[0]*1.02 for shape in timings for t in shape['median_ns']))
    return dict(comparisons=comparisons, shapes=timings, weighted_ns=weighted,
                winner=best, mode=best if passed else 0, settings=MODES[best-1],
                savings_pct=[round(100*(1-t[best]/t[0]),3) for t in weighted])


def report(root):
    if (root/'exit').read_text().strip() != '0':
        raise ValueError('Trial failed')
    return dict(build=guard(root/'build.csv'), probe=guard(root/'probe.csv'),
                **score((root/'probe.txt').read_text()))


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
