"""Require valid parity and alternating time pairs at both column counts."""
import math
from pathlib import Path
from statistics import median
import sys


def score(text):
    residency, data = measurements(text)
    if residency != 'resident 1 2':
        raise ValueError('Recheck block residency')
    return data


def measurements(text):
    lines = iter(text.splitlines())
    residency = next(lines, None)
    if residency not in ('resident 1 2', 'resident 2 4'):
        raise ValueError('Unexpected residency')
    data = {}
    for n in (4, 5):
        if next(lines, None) != f'parity {n} {2*16*260*n}':
            raise ValueError('Missing parity')
        pairs = []
        for rep in range(20):
            label, cols, index, a, b = next(lines, '').split()
            pair = float(a), float(b)
            if (label, int(cols), int(index)) != ('timing', n, rep) or not all(
                    math.isfinite(t) and t > 0 for t in pair):
                raise ValueError('Invalid rotation')
            pairs.append(pair)
        data[n] = tuple(map(median, zip(*pairs)))
    if list(lines) != ['complete']:
        raise ValueError('Incomplete or extra output')
    return residency, data


def qualified(data):
    return set(data) == {4, 5} and all(b <= .90*a for a, b in data.values())


if __name__ == '__main__':
    text = Path(sys.argv[1]).read_text()
    observed, data = measurements(text)
    print(observed)
    print('columns stock_us reduced_us reduction')
    for n, (a, b) in data.items():
        print(n, f'{a:.3f} {b:.3f} {100*(1-b/a):.3f}%')
    print('Eligible for model testing', qualified(score(text)))
