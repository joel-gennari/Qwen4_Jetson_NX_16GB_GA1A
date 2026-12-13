"""Local Round 47 challenge fixtures. Never stage these with a client."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction
from functools import lru_cache
from itertools import product
from random import Random


def pressroom(jobs, wash, rest):
    scores = {}

    def extend(used, value, ready, last, ends, free):
        scores[used] = value
        for i, (release, due, length, ink, reward) in enumerate(jobs):
            if i in used:
                continue
            earliest = max(ready, release, ends.get(ink, -rest) + rest)
            clean = ready + wash if last and ink != last else ready
            for waive in range(2 if free and earliest < clean else 1):
                finish = (earliest if waive else max(earliest, clean)) + length
                if finish <= due:
                    extend(used.union([i]), value + reward, finish, ink,
                           ends | {ink: finish}, free and not waive)

    extend(frozenset(), 0, 0, None, {}, True)
    return list(scores.values()).count(max(scores.values()))


def vouchers(events):
    # Keep one expiration per unit. Checkpoints are ordered by save position.
    wallet, saved, lost = [], {}, 0
    for time, op, x, y in events:
        if op == 1:
            wallet.extend([time+y] * x)
        elif op == 2:
            wallet = sorted(t for t in wallet if t > time)
            lost += max(0, x-len(wallet))
            wallet = wallet[x:]
        elif op == 3:
            saved.pop(x, None)
            saved[x] = wallet[:]
        elif x in saved:
            while next(reversed(saved)) != x:
                saved.popitem()
            wallet = saved[x][:]
    return lost


def canonical(colors):
    return min(colors[i:] + colors[:i] for i in range(len(colors)))


def enamel(ring, steps):
    scores = {canonical(tuple(ring)): 0}
    for _ in range(steps):
        after = {}
        for colors, score in scores.items():
            for i in range(len(colors)):
                a, b, *tail = colors[i:] + colors[:i]
                design = canonical(((2*a + b) % 5, *tail))
                after[design] = max(after.get(design, -100), score + a - b)
        scores = after
    return list(scores.values()).count(max(scores.values()))


def probes(patterns, costs):
    # Candidates are partitioned by whether the possible bad report is spent.
    ones = [frozenset(i for i, row in enumerate(patterns) if row[j])
            for j in range(len(costs))]
    all_rows = frozenset(range(len(patterns)))

    @lru_cache(None)
    def best(unused, clean, spent):
        if len(clean) + len(spent) <= 1:
            return 0
        result = float('inf')
        for j in unused:
            worst = 0
            for matching in (ones[j], all_rows - ones[j]):
                child = best(unused - {j}, clean & matching,
                             (spent & matching) | (clean - matching))
                worst = max(worst, costs[j] + child)
            result = min(result, worst)
        return result

    cost = best(frozenset(range(len(costs))), all_rows, frozenset())
    return -1 if cost == float('inf') else cost


def draws(red, blue, reports):
    likelihood = [Fraction(0), Fraction(0)]
    for sequence in product(*[(0, 1) if x == -1 else (x,) for x in reports]):
        for start in (0, 1):
            bag, weight = start, Fraction(1)
            stock = [blue[:], red[:]]
            for color in sequence:
                if stock[color][bag] == 0:
                    weight = 0
                    break
                weight *= Fraction(stock[color][bag], stock[0][bag] + stock[1][bag])
                stock[color][bag] -= 1
                stock[color][1-bag] += 1
                bag ^= color
            likelihood[start] += weight
    total = sum(likelihood)
    return 1000000 * likelihood[0] // total if total else -1


def turntable(arrows, ticks):
    carts = {i: d for i, d in enumerate(arrows) if d}
    distance = 0
    for _ in range(ticks):
        dest = {i: (i+d) % len(arrows) for i, d in carts.items()}
        counts = Counter(dest.values())
        failed = {i for i, j in dest.items() if counts[j] > 1}
        while True:
            blocked = {i for i, j in dest.items() if j in failed} - failed
            if not blocked:
                break
            failed.update(blocked)
        carts = {(i if i in failed else dest[i]): (-d if i in failed else d)
                 for i, d in carts.items()}
        distance += len(carts) - len(failed)
    return distance


# Hand-calculated hidden anchors include degenerate and boundary conditions.
BANK = {
    'pressroom': (pressroom, [
        ([[], 0, 0], 1),
        ([[[0,1,1,1,0]]*5, 0, 0], 6),
        ([[[0,5,1,1,0]]*5, 0, 0], 32),
        ([[[0,1,1,1,1],[1,2,1,2,1],[2,3,1,3,1]], 2, 0], 3)]),
    'vouchers': (vouchers, [
        ([[]], 0),
        ([[[0,1,2,1],[0,3,1,0],[1,4,1,0],[1,2,3,0]]], 3),
        ([[[2,1,1,2],[2,3,3,0],[2,2,3,0],[2,4,3,0],[2,2,3,0]]], 4)]),
    'enamel': (enamel, [
        ([[0], 0], 1), ([[0,0,0,0,0], 4], 1),
        ([[2,1,0], 1], 2), ([[4,1,4,1], 1], 1),
        ([[1,1,2,1,2], 2], 4)]),
    'probes': (probes, [
        ([[[0]], [2]], 0),
        ([[[1,1],[0,0]], [3,4]], -1),
        ([[[0,0,0],[1,1,1]], [2,3,4]], 9)]),
    'draws': (draws, [
        ([[0,0], [0,0], []], 500000),
        ([[0,0], [0,0], [-1]], -1),
        ([[1,0], [2,1], [1]], 1000000),
        ([[1,1], [1,0], [1]], 333333)]),
    'turntable': (turntable, [
        ([[0,0,0], 18], 0), ([[1,-1,0], 1], 2),
        ([[1,1,1,1], 3], 12), ([[1,1,0,-1], 1], 0)]),
}


# Feedback inputs are fixed independently of the hidden sampling stream.
PUBLIC = {
    'pressroom': [
        [[[0,2,1,1,2],[0,2,1,2,2],[0,2,1,3,2]], 3, 1],
        [[[0,1,1,1,1],[1,2,1,2,1],[2,3,1,1,1]], 0, 2],
        [[[0,3,2,1,4],[0,2,1,2,2],[1,4,1,3,2],[2,4,2,2,4]], 2, 1],
        [[[0,1,2,1,8],[0,1,1,2,0],[0,2,1,3,-1]], 4, 4],
        [[[0,1,1,1,0],[4,5,1,2,0],[5,6,1,1,0]], 3, 3]],
    'vouchers': [
        [[[0,1,3,4],[1,1,2,1],[1,2,2,0],[2,2,4,0]]],
        [[[0,1,4,2],[0,3,1,0],[1,2,6,0],[2,4,1,0],[2,2,4,0]]],
        [[[0,3,1,0],[0,1,3,7],[0,3,2,0],[0,4,1,0],[0,4,2,0],[0,2,3,0]]],
        [[[1,3,2,0],[1,1,4,8],[1,3,3,0],[1,3,2,0],[2,4,3,0],[2,2,4,0],
          [2,4,2,0],[2,2,2,0]]],
        [[[1,1,5,6],[1,3,4,0],[2,2,4,0],[2,4,4,0],[3,2,6,0],[3,4,4,0],[3,2,5,0]]]],
    'enamel': [
        [[0,1,2,3,4], 1], [[3,2,1,0], 1], [[2,1,2,1], 2],
        [[4,0,4,1,3,2], 4], [[0,1,2,0,1,2], 0]],
    'probes': [
        [[[0,0,0,1],[1,1,1,0]], [2,7,1,4]],
        [[[0,1,0],[1,1,1]], [1,2,1]],
        [[[1,1,0],[1,1,0]], [3,4,8]],
        [[[0,0,0,0,0],[1,1,1,0,0],[1,0,0,1,1]], [3,2,8,1,4]],
        [[[0,0,1]], [9,5,7]]],
    'draws': [
        [[1,0], [0,1], [1,1]], [[0,0], [1,2], [-1,0]],
        [[1,2], [1,1], [-1,1,0]], [[0,1], [0,1], [-1]],
        [[1,1], [0,0], [0]]],
    'turntable': [
        [[1,1,0,-1,-1], 2], [[1,-1,1,-1], 4], [[1,1,-1,0], 1],
        [[1,0,-1,0,0], 3], [[-1,0,1,0,-1,1], 0]],
}


def sample(key, rng):
    pick, rand = rng.choice, rng.randint
    if key == 'pressroom':
        jobs = []
        for _ in range(rand(3, 5)):
            start = rand(0, 10)
            jobs.append([start, start+rand(1, 8), rand(1, 4), rand(1, 3), pick([0,0,1,1,2,2,3])])
        if rand(0, 4) == 0:
            jobs[-1] = pick(jobs[:-1])[:]
        return [jobs, rand(0, 5), rand(0, 5)]
    if key == 'vouchers':
        # Bias toward reusing checkpoint names, including after an overwrite.
        events = []
        t = 0
        for _ in range(rand(12, 23)):
            op = pick([1,1,1,2,2,3,3,4,4])
            x = rand(1, 8) if op <= 2 else rand(1, 3)
            events.append([t, op, x, rand(1, 10) if op == 1 else 0])
            t += pick([0,0,1,1,2])
        events.append([min(t, 30), 2, rand(1, 8), 0])
        for row in events:
            row[0] = min(row[0], 30)
        return [events]
    if key == 'enamel':
        n = rand(4, 7)
        colors = [rand(0, 4) for _ in range(n)]
        return [colors, rand(1, n-1)]
    if key == 'probes':
        n = pick([3, 4, 5, 5, 6, 6])
        if rand(0, 3):
            # Construct well-separated rows to include feasible trees.
            words = list(product((0, 1), repeat=n))
            rng.shuffle(words)
            patterns = []
            target = rand(2, 5)
            for word in words:
                if all(sum(a != b for a, b in zip(word, row)) >= 3 for row in patterns):
                    patterns.append(list(word))
                if len(patterns) == target:
                    break
        else:
            patterns = [[rand(0, 1) for _ in range(n)] for _ in range(rand(2, 5))]
        return [patterns, [rand(1, 9) for _ in range(n)]]
    if key == 'draws':
        return [[rand(0, 4), rand(0, 4)], [rand(0, 4), rand(0, 4)],
                [pick([-1,-1,0,1]) for _ in range(rand(2, 7))]]
    if key == 'turntable':
        return [[rand(-1, 1) for _ in range(rand(3, 9))], rand(1, 18)]
    raise KeyError(key)


def cases(key):
    oracle, anchors = BANK[key]
    rows = [[deepcopy(args), expected] for args, expected in anchors]
    rng = Random('challenge47-' + key)
    while len(rows) < 64:
        args = sample(key, rng)
        if args not in PUBLIC[key] and all(prev != args for prev, _ in rows):
            rows.append([args, oracle(*args)])
    return rows


def examples(key):
    oracle, _ = BANK[key]
    return [[deepcopy(args), oracle(*args)] for args in PUBLIC[key]]
