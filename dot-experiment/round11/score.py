"""Validate T7 comparison output, including parity and every rotation."""
import math
from pathlib import Path
from statistics import median
import sys


def score(text):
    lines = iter(text.splitlines())
    for mode in range(3):
        label, idx, regs, shared, local = next(lines, '').split()
        if (label != 'resources' or int(idx) != mode or int(regs) <= 0 or
                int(shared) < (1536 if mode == 2 else 0) or int(local) < 0):
            raise ValueError('Unexpected kernel attributes')
    for n in (2, 3, 4):
        if next(lines, None) != f'parity {n} {4*n*512*8}':
            raise ValueError('Missing parity')
    results = []
    for n in (2, 3, 4):
        rows = []
        for i in range(18):
            label, size, rep, a, b, c = next(lines, '').split()
            us = tuple(map(float, (a, b, c)))
            if ((label, int(size), int(rep)) != ('timing', n, i) or
                    not all(math.isfinite(t) and t > 0 for t in us)):
                raise ValueError('Invalid timing row')
            rows.append(us)
        base, fixed, shared = map(median, zip(*rows))
        results.append((n, base, fixed, shared, 100*(1-fixed/base), 100*(1-shared/base)))
    if list(lines) != ['complete']:
        raise ValueError('Incomplete or extra output')
    return results


def qualified(results):
    return [name for name, k in [('fixed', 4), ('shared', 5)]
            if all(row[k] >= 1 for row in results)]


if __name__ == '__main__':
    results = score(Path(sys.argv[1]).read_text())
    print('positions\tt7_us\tfixed_us\tshared_us\tfixed_gain_pct\tshared_gain_pct')
    for row in results:
        print(row[0], *(f'{t:.3f}' for t in row[1:]), sep='\t')
    print('Eligible for inference testing', ', '.join(qualified(results)) or 'none')
