"""Validate the two column counts, parity totals and paired timing records."""
import math
from pathlib import Path
from statistics import median
import sys


def score(text):
    lines = iter(text.splitlines())
    data = {}
    for n in (4, 5):
        if next(lines, None) != f'parity {n} {248320*n}':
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
    return data


def qualified(data):
    return set(data) == {4, 5} and all(b <= .98*a for a, b in data.values())


if __name__ == '__main__':
    data = score(Path(sys.argv[1]).read_text())
    print('columns T5_us blocks3_us reduction')
    for n, (a, b) in data.items():
        print(n, f'{a:.3f} {b:.3f} {100*(1-b/a):.3f}%')
    print('Eligible for model testing', qualified(data))
