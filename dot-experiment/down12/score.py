"""Reject incomplete device records. Qualify each format independently."""
import math
from pathlib import Path
from statistics import median
import sys

KINDS = ('xs', 's')
SHAPES = (2, 3, 4)
MODES = ('grouped', 'signs', 'both')


def score(raw):
    lines = iter(raw.splitlines())
    for kind, signs in zip(KINDS, (128, 256)):
        for mode, minimum in enumerate((0, 0, 4*signs, 20*signs)):
            label, name, idx, regs, shared, local = next(lines, '').split()
            if ((label, name, int(idx)) != ('resources', kind, mode) or
                    int(regs) <= 0 or int(shared) < minimum or int(local) < 0):
                raise ValueError('Unexpected kernel attributes')
    for kind in KINDS:
        for n in SHAPES:
            if next(lines, '') != f'parity {kind} {n} {6*n*2048*8}':
                raise ValueError('Missing parity')
    results = {}
    for kind in KINDS:
        for n in SHAPES:
            rows = []
            for rep in range(20):
                label, name, size, idx, *data = next(lines, '').split()
                us = tuple(map(float, data))
                if ((label, name, int(size), int(idx)) != ('timing', kind, n, rep)
                        or len(us) != 4 or not all(math.isfinite(t) and t > 0 for t in us)):
                    raise ValueError('Invalid timing row')
                rows.append(us)
            results[kind, n] = tuple(map(median, zip(*rows)))
    if list(lines) != ['complete']:
        raise ValueError('Incomplete or extra output')
    return results


def qualified(results, kind):
    return [mode for i, mode in enumerate(MODES, 1)
            if all(results[kind, n][i] <= 0.99*results[kind, n][0] for n in SHAPES)]


if __name__ == '__main__':
    results = score(Path(sys.argv[1]).read_text())
    print('type\tn\tt7_us\tgrouped_us\tsigns_us\tboth_us\tgrouped_pct\tsigns_pct\tboth_pct')
    for (kind, n), row in results.items():
        gains = [100*(1-value/row[0]) for value in row[1:]]
        print(kind, n, *(f'{v:.3f}' for v in (*row, *gains)), sep='\t')
    for kind in KINDS:
        print(kind, 'eligible for inference testing', ', '.join(qualified(results, kind)) or 'none')
