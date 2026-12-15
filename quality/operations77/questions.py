"""Fresh synthetic instances, graded independently of the tool implementation."""
from itertools import permutations

# Jobs use (label, release time, processing time). An idle machine skips
# directly to the next release and never chooses to wait for a shorter job.
BANK = (
    ((0,7), (2,3), (4,2), (7,1), (10,2)),
    ((4,6), (0,8), (2,1), (1,7), (7,1), (9,2)),
    ((3,3), (6,2), (7,4), (6,3), (15,1), (5,2)),
    ((2,6), (1,2), (4,1), (2,6), (12,2)),
    ((4,2), (4,2), (8,1), (2,3), (11,3), (6,7)),
    ((0,5), (6,4), (3,3), (2,3), (7,2), (9,2), (19,4)),
)


def reference(pairs):
    # Exhaustively find the unique non-idling order satisfying the priority rule.
    valid = []
    for order in permutations(range(len(pairs))):
        finish = [0] * len(pairs)
        now = 0
        for pos, selected in enumerate(order):
            release, size = pairs[selected]
            start = max(now, release)
            remaining = order[pos+1:]
            if any(max(now, pairs[k][0]) < start or
                   (pairs[k][0] <= start and (pairs[k][1], k) < (size, selected))
                   for k in remaining):
                break
            now = finish[selected] = start + size
        else:
            valid.append(finish)
    if len(valid) != 1:
        raise ValueError('Ambiguous exercise')
    return valid[0]


def examples():
    for pairs in BANK:
        rows = ', '.join(f'({chr(65+i)},{arrival},{duration})'
                         for i, (arrival, duration) in enumerate(pairs))
        question = ('One machine runs one job at a time, without preemption. When free, take '
                    'the shortest available job, breaking ties by alphabetically earliest name. '
                    'Jobs are (name, arrival minute, duration): ' + rows +
                    '. Give completion minutes in alphabetical job order. Return only a JSON array of integers.')
        yield question, reference(pairs)
