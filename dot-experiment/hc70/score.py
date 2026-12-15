"""Require parity counts and two seed-independent threshold checks."""
from math import isfinite
from pathlib import Path
from statistics import median
import sys


def score(text):
    lines = iter(text.splitlines())
    result = {}
    for seed in (70103, 70419):
        for n in (4,5):
            if next(lines, '') != f'parity {seed} {n} {2*16*n*260*6}':
                raise ValueError('Incomplete parity')
            values = []
            for i in range(28):
                row = next(lines, '').split()
                if len(row)!=11 or row[:4]!=['timing',str(seed),str(n),str(i)]:
                    raise ValueError('Timing schedule changed')
                times = list(map(float,row[4:]))
                if not all(isfinite(t) and t>0 for t in times):
                    raise ValueError('Invalid timing')
                values.append(times)
            result[seed,n] = [median(column) for column in zip(*values)]
    if next(lines, '')!='complete' or next(lines, None) is not None:
        raise ValueError('Unexpected trailer')
    return result


def selected(result):
    def faster(m, seed):
        return all(result[seed,n][m] <= 0.9*result[seed,n][0] for n in (4,5))
    candidates = [m for m in range(1,7) if faster(m,70103)]
    if not candidates:
        return None
    m = min(candidates, key=lambda m: sum(result[70103,n][m] for n in (4,5)))
    return m if faster(m,70419) else None


if __name__ == '__main__':
    results = score(Path(sys.argv[1]).read_text())
    for key,row in results.items():
        print(*key, *(f'{v:.3f}' for v in row))
    print('qualified',selected(results))
