"""Require complete parity, timing rotations and an independent winner replay."""
from pathlib import Path
from statistics import median
import sys

VARIANTS = ((4,2,0), (4,1,1), (4,2,1), (4,2,2), (8,1,2), (8,2,2))


def score(raw):
    lines = iter(raw.splitlines())
    for mode in range(7):
        tag, idx, regs, shared, local = next(lines, '').split()
        if ((tag, int(idx)) != ('resources', mode) or int(regs) <= 0
                or int(shared) < (8192 if mode >= 4 else 0) or int(local) < 0):
            raise ValueError('Unexpected kernel attributes')
    rows = {}
    for p, reps, cols in [(0,14,7), (1,20,2)]:
        for n in (5,4):
            if next(lines, '') != f'dots {p} {n} 32768':
                raise ValueError('Missing exhaustive dot tests')
            if next(lines, '') != f'parity {p} {n} {n*512*8*2*(cols-1)}':
                raise ValueError('Missing parity')
            times = []
            for r in range(reps):
                tag, stage, size, idx, *values = next(lines, '').split()
                ns = tuple(map(int, values))
                if ((tag, int(stage), int(size), int(idx)) != ('timing', p, n, r)
                        or len(ns) != cols or min(ns) <= 0):
                    raise ValueError('Invalid rotation')
                times.append(ns)
            medians = tuple(map(median, zip(*times)))
            if p == 0:
                best = min(range(1,cols), key=medians.__getitem__)
                if next(lines, '') != f'selected {n} {best}':
                    raise ValueError('Incorrect winner')
                rows[n] = (best, medians)
            else:
                rows[n] += (medians,)
    if list(lines) != ['complete']:
        raise ValueError('Incomplete or extra output')
    return rows


def qualified(rows):
    return {n:VARIANTS[m-1] for n,(m,a,b) in rows.items()
            if 100*a[m] <= 85*a[0] and 100*b[1] <= 85*b[0]}


if __name__ == '__main__':
    results = score(Path(sys.argv[1]).read_text())
    print('n mode search_gain_pct control_us candidate_us replay_gain_pct')
    for n, (m, search, replay) in results.items():
        print(n, m, f'{100*(1-search[m]/search[0]):.2f}',
              *(f'{v/1000:.3f}' for v in replay), f'{100*(1-replay[1]/replay[0]):.2f}')
    print('Eligible', qualified(results) or 'none')
