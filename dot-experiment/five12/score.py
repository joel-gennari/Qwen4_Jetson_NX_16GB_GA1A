"""Validate five-position CUDA parity and balanced timing samples."""
import math
from pathlib import Path
from statistics import median
import sys

SHAPES = {'gate': 512, 'xs': 2048, 's': 2048}


def score(text):
    lines = iter(text.splitlines())
    results = {}
    for name, rows in SHAPES.items():
        if next(lines, None) != f'parity {name} {2*5*8*rows}':
            raise ValueError(f'Missing parity for {name}')
        pairs = []
        for r in range(20):
            tag, shape, rep, a, b = next(lines, '').split()
            pair = float(a), float(b)
            if ((tag, shape, int(rep)) != ('timing', name, r) or
                    not all(math.isfinite(t) and t > 0 for t in pair)):
                raise ValueError('Invalid timing')
            pairs.append(pair)
        base, trial = map(median, zip(*pairs))
        results[name] = (base, trial, 100*(1-trial/base))
    if list(lines) != ['complete']:
        raise ValueError('Incomplete or extra output')
    return results


def qualified(results):
    return [name for name, (base, trial, _) in results.items() if trial <= 0.99*base]


if __name__ == '__main__':
    results = score(Path(sys.argv[1]).read_text())
    print('shape\tfallback_us\tfive_us\treduction_pct')
    for shape, row in results.items():
        print(shape, *(f'{x:.3f}' for x in row), sep='\t')
    print('Eligible', ', '.join(qualified(results)) or 'none')
