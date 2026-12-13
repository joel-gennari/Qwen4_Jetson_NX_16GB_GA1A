"""Mac-only checks. Do not include these in prompts or send them to the board."""
from collections import Counter
from functools import lru_cache
from itertools import combinations, groupby
from random import Random

BIG = 2**60 + 3


def beacon(xs, credits):
    for length in range(len(xs), 0, -1):
        for start in range(len(xs)):
            arc = (xs + xs)[start:start+length]
            runs = sum(value == 0 for value, _ in groupby(arc))
            if min(arc) >= 0 and arc.count(0) + runs <= credits:
                return length
    return 0


def crate(weights, cap):
    if any(x > cap for x in weights):
        return -1
    dp = [0]
    for stop in range(1, len(weights) + 1):
        batches = (weights[j:stop] for j in range(stop))
        dp.append(min(dp[stop-len(b)] + 3 + max(b) - min(b) + 2*(len(b) == 1)
                      for b in batches if sum(b) <= cap))
    return dp[-1]


def raffle(events, life):
    tickets = []
    for i, (now, who) in enumerate(events):
        tickets = [t for t in tickets if t[0] > now]
        if who > 0:
            tickets.append((now + life, i, who))
        else:
            first = next((t for t in tickets if t[2] == -who), None)
            if first:
                tickets.remove(first)
    by_count = Counter(t[2] for t in tickets)
    return max(by_count, key=by_count.get, default=0)  # order of first live purchase


def relay(samples, high, low):
    valid = [(i, x) for i, x in enumerate(samples, 1) if x >= 0]
    for (i, x), (_, y), (_, z) in zip(valid, valid[1:], valid[2:]):
        if x >= high and min(y, z) >= low:
            return i
    return 0


def tiles(xs, width):
    starts = range(len(xs) - width + 1)
    return max((2 * min(sum(xs[i:i+width]), sum(xs[j:j+width]))
                for i, j in combinations(starts, 2) if j-i > width), default=0)


def tolls(trips, cap):
    result = 0
    for _, entries in groupby(trips, key=lambda row: row[0] // 1440):
        until = total = 0
        for t, cost in entries:
            if t >= until:
                until = t + 60
                total += cost
            else:
                total += (cost + 1) // 2
        result += min(total, cap)
    return result


def ferry(queue, limit, turns):
    waiting = [x for x in queue if x <= limit]
    start = sum(waiting)
    for _ in range(turns):
        space = limit
        skipped = []
        for x in waiting:
            if x <= space:
                space -= x
            else:
                skipped.append(x)
        waiting = skipped[1:] + skipped[:1]
    return start - sum(waiting)


def poll(ballots):
    voters = set()
    live = []
    for voter, choice in reversed(ballots):
        if voter not in voters and choice:
            live.append(choice)
        voters.add(voter)
    return max(reversed(live), key=live.count, default=-1)


def ribbon(sizes, target):
    @lru_cache(None)
    def cost(i, j):
        current = sum(sizes[i:j])
        if current == target:
            return 0
        if current < target:
            return float("inf")
        return current + min(cost(i+1, j), cost(i, j-1))

    best = cost(0, len(sizes))
    return -1 if best == float("inf") else best


def roster(days, required):
    best = 0
    for i in range(len(days)):
        short = []
        for j in range(i, len(days)):
            if days[j] < required - 1:
                break
            if days[j] < required:
                if len(short) >= 2 or j-1 in short:
                    break
                short.append(j)
            best = max(best, j+1-i)
    return best


def mosaic(colors, palette):
    if len(colors) <= 1:
        return 0
    costs = {(c, c): int(c != colors[0]) for c in range(palette)}
    for old in colors[1:]:
        new = {}
        for (first, last), cost in costs.items():
            for c in range(palette):
                if c != last:
                    key = first, c
                    new[key] = min(new.get(key, len(colors) + 1), cost + (c != old))
        costs = new
    return min((v for (a, b), v in costs.items() if a != b), default=-1)


def drain(events, rate, capacity):
    arrivals = Counter()
    for minute, volume in events:
        arrivals[minute] += volume
    lost = level = previous = 0
    for minute, volume in sorted(arrivals.items()):
        incoming = volume + max(0, level - rate * (minute - previous))
        level = min(incoming, capacity)
        lost += incoming - level
        previous = minute
    return lost


# Independent hand checks first, then deterministic sampled cases.
BANK = {
    'beacon': (beacon, [
        ([[], 1], 0), ([[0]*24, 24], 23), ([[0, -1, 0], 3], 2),
        ([[0, 3, -1, 0], 3], 3), ([[BIG, -BIG, 0, 1], 1], 2)]),
    'crate': (crate, [
        ([[], 1], 0), ([[2, 9], 8], -1), ([[4, 4, 1, 1], 9], 6),
        ([[BIG, BIG], 2*BIG], 3), ([[2, 2, 2], 4], 8)]),
    'raffle': (raffle, [
        ([[], 2], 0), ([[[0, 1], [0, 2], [0, 1], [0, -1]], 1], 2),
        ([[[2, 4], [4, -3]], 2], 0), ([[[0, 7], [2, 7], [3, -7]], 3], 0),
        ([[[BIG, 4], [BIG+1, 7]], 1], 7)]),
    'relay': (relay, [
        ([[], 2, 0], 0), ([[-1, 2, -1, 0, 0], 2, 0], 2),
        ([[BIG, BIG+1, BIG, BIG], BIG+1, BIG], 2), ([[4, 4, 3], 4, 3], 1),
        ([[7, 0, 6, 4, 3], 6, 3], 3)]),
    'tiles': (tiles, [
        ([[], 2], 0), ([[-1, 3, -5], 1], -10), ([[3, 3, 3, 3], 2], 0),
        ([[BIG, BIG+1, BIG+2], 1], 2*BIG), ([[4, 9, 0, 8, 1], 2], 18)]),
    'tolls': (tolls, [
        ([[], 5], 0), ([[[0, 0], [0, 7], [59, 3], [60, 7]], 20], 13),
        ([[[1439, 8], [1440, 8]], 7], 14), ([[[0, 1], [1, BIG]], BIG], 1+(BIG+1)//2),
        ([[[0, 3], [30, 3], [61, 3]], 6], 6)]),
    'ferry': (ferry, [
        ([[], 2, 2], 0), ([[4, 5, 3, 2], 5, 2], 9), ([[1, 2, 3], 4, 0], 0),
        ([[BIG, 4, 5, 2], 5, 2], 6), ([[2, 3, 1], 3, 1], 3)]),
    'poll': (poll, [
        ([[]], -1), ([[[1, 2], [2, 3], [1, 2]]], 3),
        ([[[1, BIG], [1, 0]]], -1), ([[[1, 2], [2, 1], [3, 1]]], 1),
        ([[[1, 2], [2, 3], [3, 2], [1, 0]]], 3)]),
    'ribbon': (ribbon, [
        ([[], 0], 0), ([[2, 4, 6], 8], -1), ([[1, 2, 3], 0], 10),
        ([[BIG, 2, 1], 2], BIG+6), ([[5, 2, 5], 7], 12)]),
    'roster': (roster, [
        ([[], 2], 0), ([[0, -1, 1, 0], 1], 2), ([[2, 2, 3, 2], 3], 3),
        ([[0, 1, 0, 1, 0], 1], 4), ([[BIG-1, BIG, BIG-1], BIG], 3)]),
    'mosaic': (mosaic, [
        ([[], 1], 0), ([[0], 1], 0), ([[0, 0], 1], -1),
        ([[1, 0, 1], 2], -1), ([[1, 0, 1], 3], 1), ([[0]*12, 4], 6)]),
    'drain': (drain, [
        ([[], 2, 5], 0), ([[[1, 6], [0, 7], [1, 4]], 3, 5], 9),
        ([[[0, BIG], [1, 7]], 1, BIG], 6), ([[[0, 2], [9, 4]], 0, 0], 6),
        ([[[2, 2], [1, 2], [0, 8]], 8, 4], 4)]),
}


def sample(slug, rng):
    r = rng.randint

    def vector(size, lo, hi):
        return [r(lo, hi) for _ in range(r(1, size))]

    if slug == 'beacon':
        return [vector(24, -1, 2), r(0, 6)]
    if slug == 'crate':
        return [vector(14, 1, 9), r(6, 24)]
    if slug == 'raffle':
        return [[[t, rng.choice([-1, 1, 1]) * r(1, 4)] for t in sorted(vector(32, 0, 9))], r(1, 8)]
    if slug == 'relay':
        return [vector(40, -1, 9), r(5, 9), r(0, 4)]
    if slug == 'tiles':
        return [vector(30, -9, 9), r(1, 6)]
    if slug == 'tolls':
        start = r(1250, 1440)
        return [[[t, r(0, 29)] for t in sorted(vector(30, start, start+360))], r(0, 260)]
    if slug == 'ferry':
        return [vector(18, 1, 13), r(1, 13), r(1, 5)]
    if slug == 'poll':
        return [[[r(1, 8), r(0, 4)] for _ in range(r(1, 32))]]
    if slug == 'ribbon':
        sizes = vector(14, 1, 9)
        i = r(0, len(sizes))
        return [sizes, rng.choice([sum(sizes[i:r(i, len(sizes))]), r(0, sum(sizes))])]
    if slug == 'roster':
        required = r(1, 6)
        return [vector(28, required-2, required+2), required]
    if slug == 'mosaic':
        palette = r(1, 4)
        return [vector(12, 0, palette-1), palette]
    if slug == 'drain':
        return [[[r(0, 16), r(0, 12)] for _ in range(r(1, 30))], r(0, 12), r(0, 30)]
    raise KeyError(slug)


def cases(task_id):
    oracle, edges = BANK[task_id]
    rng = Random("decomp45-" + task_id)
    rows = [[args, expected] for args, expected in edges]
    while len(rows) < 84:
        args = sample(task_id, rng)
        if all(args != prev for prev, _ in rows):
            rows.append([args, oracle(*args)])
    return rows
