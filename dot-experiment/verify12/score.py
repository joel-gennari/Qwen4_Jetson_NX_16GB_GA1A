"""Check all parity messages and score all five arms in each rotation."""
import math
from pathlib import Path
from statistics import median
import sys

SHAPES = (12288, 65536, 248320)
ARMS = ('T5', 'stripe', 'pitch1168', 'blocks3', 'blocks4')


def score(text):
    lines = iter(text.splitlines())
    data = []
    for n in SHAPES:
        if next(lines, None) != f'OK rows {n} parity four stripes':
            raise ValueError('Missing parity')
        samples = []
        for _ in range(20):
            key, *values = next(lines, '').split()
            times = list(map(float, values))
            if key != str(n) or len(times) != len(ARMS) or not all(
                    math.isfinite(t) and t > 0 for t in times):
                raise ValueError('Invalid timing')
            samples.append(times)
        data.append(tuple(map(median, zip(*samples))))
    if next(lines, None) != 'complete' or next(lines, None) is not None:
        raise ValueError('Incomplete or extra rows')
    return data


def qualified(data):
    if len(data) != len(SHAPES):
        raise ValueError('Missing shape')
    return [i for i in range(1, len(ARMS)) if all(row[i] <= .99*row[0] for row in data)]


if __name__ == '__main__':
    data = score(Path(sys.argv[1]).read_text())
    print('rows', *ARMS, '(microseconds)')
    for n, row in zip(SHAPES, data):
        print(n, *(f'{t:.3f}' for t in row))
        print('reduction', *(f'{100*(1-t/row[0]):.3f}%' for t in row))
    print('Qualified', [ARMS[i] for i in qualified(data)])
