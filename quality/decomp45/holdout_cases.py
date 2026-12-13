"""Second-bank oracles and fixtures. Never send these to the model."""
from fractions import Fraction
from functools import lru_cache
from itertools import groupby
from random import Random

BIG = 2**60 + 3


def postbag(stamps, routes, goal):
    if not goal:
        return 0
    fresh = {0}
    used = set()
    for minute, group in groupby(sorted(zip(stamps, routes)), key=lambda pair: pair[0]):
        edges = [route for _, route in group]
        once = {v for u, v in edges if u in fresh}
        used.update({v for u, v in edges if u in used or u in once})
        fresh.update(once)
        if goal in used or goal in fresh:
            return minute
    return -1


def outlet(n, cables, edits):
    parents = dict(cables + edits)
    powered = {0}
    for _ in range(n):
        powered.update(d for d, parent in parents.items() if parent in powered)
    return len(powered) - 1


def orchard(row, nights):
    resumes = {}
    for night in range(nights):
        old = row
        row = old.copy()
        offers = {i: set() for i, x in enumerate(old) if x == 0 and resumes.get(i, 0) <= night}
        for i, x in enumerate(old):
            if x > 0:
                for j in (i-1, i+1):
                    if j in offers:
                        offers[j].add(x)
                        row[i] = 0
        for i, options in offers.items():
            if len(options) == 2:
                resumes[i] = night + 3
            elif options:
                row[i] = next(iter(options))
    return row.count(1) - row.count(2)


def dividend(weights, cents, start, account):
    quotas = [Fraction(cents*w, sum(weights)) for w in weights]
    remaining = cents - sum(map(int, quotas))
    order = sorted(range(len(weights)), key=lambda i: (-(quotas[i] % 1), (i-start) % len(weights)))
    return int(quotas[account]) + (account in order[:remaining])


def ledgerbook(events, floor):
    deltas = [0]
    for op, x in events:
        if op == 1:
            deltas.append(0)
        elif op == 4 and sum(deltas) + x >= floor:
            deltas[-1] += x
        elif len(deltas) > 1:
            inner = deltas.pop()
            if op == 2:
                deltas[-1] += inner
    return deltas[0]


def mixdown(raw, master):
    @lru_cache(None)
    def cost(i, j):
        if not i or not j:
            return 2*i + 3*j
        choices = [2 + cost(i-1, j), 3 + cost(i, j-1),
                   4*(raw[i-1] != master[j-1]) + cost(i-1, j-1)]
        if min(i, j) >= 2 and raw[i-2:i] == master[j-2:j][::-1]:
            choices.append(1 + cost(i-2, j-2))
        return min(choices)
    return cost(len(raw), len(master))


def stitch(values, colors):
    @lru_cache(None)
    def score(lo, hi):
        if hi <= lo:
            return 0
        options = [score(lo, hi-1)]
        for i in range(lo, hi):
            if colors[i] != colors[hi]:
                seam = values[i] * values[hi] - (hi - i - 1)
                options.append(seam + score(lo, i-1) + score(i+1, hi-1))
        return max(options)
    return score(0, len(values)-1)


def kiln(arrivals, jobs):
    todo = set(range(len(jobs)))
    now = last = 0
    while todo:
        now = max(now, min(arrivals[i] for i in todo))
        _, duration, i = min((-(jobs[i][0] + (now-arrivals[i])//5), jobs[i][1], i)
                             for i in todo if arrivals[i] <= now)
        now += duration
        todo.remove(i)
        last = i+1
    return last


# Hand-derived examples are deliberately separate from the random oracles.
BANK = {
    'postbag': (postbag, [
        ([[], [], 0], 0), ([[], [], 2], -1),
        ([[0, 0], [[2, 3], [0, 2]], 3], 0),
        ([[1, 1, 1], [[0, 1], [1, 2], [2, 3]], 3], -1),
        ([[1, 1, 2, 2], [[0, 1], [1, 2], [2, 3], [3, 4]], 4], -1),
        ([[1, 1, 2, 3, 3], [[0, 1], [1, 2], [0, 2], [2, 3], [3, 4]], 4], 3),
        ([[BIG, BIG-1], [[1, 4], [0, 1]], 4], BIG)]),
    'outlet': (outlet, [
        ([1, [], []], 0), ([1, [[1, 0]], [[1, 1]]], 0),
        ([4, [[4, 3], [3, 2], [2, 1], [1, 0]], []], 4),
        ([4, [[4, 3], [3, 2], [2, 1], [1, 0]], [[2, 3]]], 1),
        ([3, [[1, 2], [2, 1], [3, 1]], [[1, 0], [1, -1]]], 0),
        ([4, [[4, 1], [2, 1], [1, 1]], [[1, 0]]], 3)]),
    'orchard': (orchard, [
        ([[], 25], 0), ([[1, 1, 2], 0], 1), ([[1, 0, 1], 1], 1),
        ([[0, 1, 0], 1], 2), ([[1, -1, 0, 2, 0], 1], -1),
        ([[1, 1, 0, 2], 2], 1), ([[1, 1, 0, 2], 3], 1), ([[1, 1, 0, 2], 5], 2),
        ([[1, 0, 0, 0, 1], 2], 3)]),
    'dividend': (dividend, [
        ([[1, 1, 1], 2, 2, 0], 1), ([[1, 1, 1], 2, 2, 1], 0),
        ([[2, 0, 1], 0, 1, 2], 0), ([[2, 1], 5, 0, 1], 2),
        ([[BIG, BIG+1], 1, 0, 1], 1), ([[1, 1], BIG, 0, 1], BIG//2)]),
    'ledgerbook': (ledgerbook, [
        ([[], -1], 0), ([[[2, 3], [4, -1], [3, 5]], -1], -1),
        ([[[1, 0], [4, 5], [1, 0], [4, 3], [2, 0], [3, 0]], 0], 0),
        ([[[4, BIG], [1, 4], [4, 2]], 0], BIG),
        ([[[4, 3], [1, 1], [4, 1], [4, -5], [4, 2]], 0], 5),
        ([[[1, 0], [4, 5], [1, 0], [4, 3], [4, -9], [2, 0]], 0], 5)]),
    'mixdown': (mixdown, [
        ([[], []], 0), ([[1], []], 2), ([[], [3, 4]], 6),
        ([[0, 1], [1, 0]], 1), ([[1, 2], [0, 2, 1]], 4),
        ([[1, 2, 3], [2, 3, 1]], 5), ([[1, 2, 3, 4], [2, 1, 4, 3]], 2)]),
    'stitch': (stitch, [
        ([[], []], 0), ([[-2, 3], [0, 1]], 0), ([[-2, -3], [1, 2]], 6),
        ([[4, 1, 1, 4], [0, 0, 1, 1]], 15),
        ([[4, -4, 5, -5], [0, 0, 1, 1]], 19),
        ([[BIG, BIG, BIG], [1, 1, 2]], BIG*BIG)]),
    'kiln': (kiln, [
        ([[], []], 0), ([[0, 0], [[1, 1], [1, 1]]], 2),
        ([[0, 0], [[1, 3], [1, 1]]], 1), ([[3, 4, 8], [[2, 5], [0, 2], [1, 2]]], 2),
        ([[0, 5, 0], [[0, 2], [1, 3], [7, 5]]], 2),
        ([[0, BIG, 1], [[2, 4], [6, 3], [0, 1]]], 2)]),
}


def sample(slug, rng):
    r = rng.randint

    def vector(n, lo, hi):
        return [r(lo, hi) for _ in range(n)]

    if slug == 'postbag':
        n = r(6, 30)
        return [vector(n, 0, 5), [vector(2, 0, 5) for _ in range(n)], r(1, 5)]
    if slug == 'outlet':
        n = r(2, 30)
        initial = [[i, r(0, i-1)] for i in range(1, n+1)]
        return [n, initial, [[r(1, n), r(-1, n)] for _ in range(r(1, 2*n))]]
    if slug == 'orchard':
        return [[rng.choice([0, 0, 0, 1, 1, 2, 2, -1]) for _ in range(r(3, 30))], r(1, 25)]
    if slug == 'dividend':
        n = r(2, 24)
        weights = vector(n, 0, 6)
        weights[r(0, n-1)] = r(1, 6)
        return [weights, rng.choice([0, BIG]) + r(1, 100), r(0, n-1), r(0, n-1)]
    if slug == 'ledgerbook':
        return [[[rng.choice([1, 1, 2, 3, 4, 4, 4]), r(-8, 8)] for _ in range(r(8, 40))],
                r(-10, 0)]
    if slug == 'mixdown':
        return [vector(r(1, 20), -1, 2), vector(r(1, 20), -1, 2)]
    if slug == 'stitch':
        n = r(4, 16)
        return [vector(n, -9, 9), vector(n, 0, 3)]
    if slug == 'kiln':
        n = r(3, 30)
        return [vector(n, 0, 30), [[r(-3, 4), r(1, 12)] for _ in range(n)]]
    raise KeyError(slug)


def cases(task_id):
    oracle, anchors = BANK[task_id]
    rng = Random("holdout45-" + task_id)
    rows = [[args, expected] for args, expected in anchors]
    while len(rows) < 84:
        args = sample(task_id, rng)
        if all(args != prev for prev, _ in rows):
            rows.append([args, oracle(*args)])
    return rows
