"""Independent finite oracles and restricted grading for reviewed answers only."""
from collections import Counter
from itertools import combinations, permutations, product
from time import monotonic

from quality.grade import grade
from quality.public32.prepare import NAMES


def strings(alphabet, low, high):
    return [''.join(x) for n in range(low, high + 1) for x in product(alphabet, repeat=n)]


def paths(grid, k):
    n = len(grid)
    walks = [([v], r, c) for r, row in enumerate(grid) for c, v in enumerate(row)]
    for _ in range(k - 1):
        walks = [(path + [grid[i][j]], i, j) for path, r, c in walks
                 for i, j in [(r-1, c), (r+1, c), (r, c-1), (r, c+1)]
                 if 0 <= i < n and 0 <= j < n]
    return min(path for path, _, _ in walks)


def cases(index):
    huge = 2**55 + 1
    if index == 18:
        for a, b in product(strings('ab', 0, 5), strings('ab', 1, 3)):
            yield [a, b], sum(a[i:i+len(b)] == b for i in range(len(a)))
    elif index == 40:
        for n in range(1, 6):
            for a in product([-3, -1, 0, 1, 2], repeat=n):
                yield [list(a)], any(sum(t) == 0 for t in combinations(a, 3))
        yield [[huge, 1, -huge]], False
        yield [[huge, 1, -huge-1]], True
    elif index == 59:
        primes = [n for n in range(2, 500) if all(n % d for d in range(2, n))]
        for n in range(4, 500):
            if n not in primes:
                yield [n], max(p for p in primes if n % p == 0)
        for n, largest in [(101*103, 103), (997*997, 997), (2**18, 2), (3**9*11, 11)]:
            yield [n], largest
    elif index == 68:
        for n in range(5):
            for a in product([0, 1, 3, 4, 6], repeat=n):
                yield [list(a)], min(([x, i] for i, x in enumerate(a) if x % 2 == 0), default=[])
        yield [[huge, huge+3, huge+1]], [huge+1, 2]
    elif index == 109:
        for n in range(7):
            for a in permutations(range(-3, n-3)):
                yield [list(a)], not n or any(list(a[i:] + a[:i]) == sorted(a) for i in range(n))
    elif index == 114:
        for n in range(1, 6):
            for a in product([-4, -2, 0, 1, 3], repeat=n):
                yield [list(a)], min(sum(a[i:j]) for i, j in combinations(range(n+1), 2))
        yield [[huge, huge+1]], huge
        yield [[-huge, huge-1, -huge]], -huge-1
    elif index == 119:
        parts = strings('()', 1, 4)
        def valid(s):
            while '()' in s:
                s = s.replace('()', '')
            return not s
        for a, b in product(parts, repeat=2):
            yield [[a, b]], 'Yes' if valid(a+b) or valid(b+a) else 'No'
    elif index == 124:
        limits = [0, 31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        for m, d in product(range(14), range(33)):
            yield [f'{m:02}-{d:02}-2025'], 1 <= m <= 12 and 1 <= d <= limits[m]
        for bad in ['', '1-12-2021', '11-1-2021', '01-01-21', '02-28-20001',
                    '02-28-20xx', ' 01-01-1999', '12/29/1900', '01-01-2000-', '2024-04-03']:
            yield [bad], False
    elif index == 129:
        grids = [[list(a[:2]), list(a[2:])] for a in permutations(range(1, 5))]
        grids += [[[7, 3, 9], [5, 1, 8], [6, 2, 4]], [[2, 6, 1], [9, 7, 8], [5, 3, 4]],
                  [[3, 9, 5], [1, 4, 8], [2, 7, 6]]]
        for grid, k in product(grids, range(1, 7)):
            yield [grid, k], paths(grid, k)
    elif index == 147:
        for n in list(range(1, 41)) + [56, 80]:
            values = [i*i - i + 1 for i in range(1, n+1)]
            yield [n], sum(sum(t) % 3 == 0 for t in combinations(values, 3))
    elif index == 154:
        for a, b in product(strings('ab', 1, 5), strings('ab', 1, 4)):
            yield [a, b], any(a[i:i+len(b)] in b+b for i in range(len(a)-len(b)+1))
        yield ['vderafx', 'dare'], False
        yield ['rvdearf', 'arde'], True
    elif index == 158:
        words = ['a', 'aaa', 'bca', 'abca', 'b', 'abab', 'dcc', 'abcd', 'd']
        for n in range(1, 5):
            for a in permutations(words, n):
                yield [list(a)], min(a, key=lambda s: (-len(set(s)), s))
    else:
        raise ValueError('Unknown task')


def assess(index, answer, finish='stop'):
    """Only after manual inspection of the complete candidate."""
    tests = list(cases(index))
    start = monotonic()
    if finish == 'stop':
        checks = Counter(grade(NAMES[index], answer, tests))
        if checks['pass'] == len(tests):
            status = 'pass'
        elif checks.keys() & {'signature', 'parse'}:
            status = 'format'
        elif checks.keys() & {'unsupported', 'timeout', 'resource-limit'}:
            status = 'restricted'
        else:
            status = 'behavior'
    else:
        status = 'cutoff' if finish == 'length' else 'failed'
        checks = Counter({status: len(tests)})
    return dict(status=status, checks=dict(checks), grade_s=round(monotonic()-start, 6))
