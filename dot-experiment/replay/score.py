"""Validate every replay shape and rotation before considering a model trial."""
import math
from pathlib import Path
from statistics import median
import sys


def score(text):
    lines = iter(text.splitlines())
    for fn in ('gated_delta_net_cuda', 'by_head', 'five_blocks'):
        key, name, registers, count, local, size = next(lines, '').split()
        if (key, name, registers, local, int(size)) != ('kernel', fn, 'registers', 'local_bytes', 0) or int(count) <= 0:
            raise ValueError('Unexpected resource report')
    if next(lines, '') != 'parity 40 OK':
        raise ValueError('Missing parity')
    result = []
    for n in (0, 2, 4):
        times = []
        for i in range(18):
            length, trial, a, b, c = next(lines, '').split()
            row = tuple(map(float, (a,b,c)))
            if (int(length), int(trial)) != (n,i) or not all(math.isfinite(x) and x > 0 for x in row):
                raise ValueError('Unexpected timing')
            times.append(row)
        a,b,c = map(median, zip(*times))
        result.append((n,a,b,c,100*(1-b/a),100*(1-c/a)))
    if list(lines) != ['complete']:
        raise ValueError('Unexpected end')
    return result


if __name__ == '__main__':
    for row in score(Path(sys.argv[1]).read_text()):
        print(row[0], *(f'{x:.3f}' for x in row[1:]), sep='\t')
