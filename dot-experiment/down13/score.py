"""Freeze the best new layout per shape on pass one, verify on pass two."""
from pathlib import Path
from statistics import median
import sys

KINDS = ('xs', 's')
SHAPES = (4, 3, 2)
MODES = ('T7', 'group8', 'group2', 'group3', 'group4', 'group5', 'group6', 'interleave2', 'interleave4')


def score(text):
    lines = iter(text.splitlines())
    records = {}

    def require(expected):
        if next(lines, '') != expected:
            raise ValueError('Expected '+expected)

    for p in (0, 1):
        require(f'pass {p}')
        for kind in KINDS:
            for m in range(len(MODES)):
                label, k, idx, regs, shared, local = next(lines, '').split()
                if ((label, k, int(idx)) != ('resources', kind, m)
                        or int(regs) <= 0 or min(int(shared), int(local)) < 0):
                    raise ValueError('Invalid resource row')
        for kind in KINDS:
            for n in reversed(SHAPES):
                require(f'parity {kind} {n} {n*2048*8*2*(len(MODES)-1)}')
        for kind in KINDS:
            for n in SHAPES:
                rows = []
                for r in range(18):
                    label, k, size, idx, *values = next(lines, '').split()
                    times = tuple(map(int, values))
                    if ((label, k, int(size), int(idx)) != ('timing', kind, n, r)
                            or len(times) != (3 if p else len(MODES)) or min(times) <= 0):
                        raise ValueError('Invalid timing row')
                    rows.append(times)
                medians = tuple(map(median, zip(*rows)))
                key = (kind, n)
                if not p:
                    m = min(range(2, len(MODES)), key=medians.__getitem__)
                    require(f'selected {kind} {n} {m}')
                    records[key] = (m, medians)
                else:
                    records[key] += (medians,)
    require('complete')
    if list(lines):
        raise ValueError('Extra output')
    return records


def qualified(records):
    # Reuse group8 only when it beats T7 twice. Require a new layout to beat
    # both existing baselines twice, even if the faster one changes across passes.
    result = {}
    for key, (m, search, replay) in records.items():
        if (100*search[m] <= 99*min(search[:2]) and 100*replay[2] <= 99*min(replay[:2])):
            result[key] = m
        elif all(100*row[1] <= 99*row[0] for row in (search, replay)):
            result[key] = 1
    return result


if __name__ == '__main__':
    rows = score(Path(sys.argv[1]).read_text())
    selected = qualified(rows)
    print('type n challenger T7_us group8_us challenger_us gain_vs_best_pct qualified')
    for key, (mode, search, replay) in rows.items():
        reduction = 100*(1-replay[2]/min(replay[:2]))
        print(*key, MODES[mode], *(f'{v/1000:.3f}' for v in replay),
              f'{reduction:.2f}', MODES[selected.get(key, 0)])
