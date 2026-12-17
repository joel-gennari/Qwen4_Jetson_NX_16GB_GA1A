"""Six held-out repairs. Export only rendered prompts, never the oracle data."""
from itertools import permutations, product

from quality.ista110.repairs import repair, vectors


def cache(ops, size):
    valid = set()
    result = []
    for start, count in ops:
        touched = {byte // size for byte in range(start, start + abs(count))}
        if count > 0:
            result.append(len(touched - valid))
            valid |= touched
        else:
            valid -= touched
    return result


def transactions(batches):
    levels = [2, 2]
    rejected = []
    for index, batch in enumerate(batches):
        # Check the minimum prefix independently on each bin.
        paths = [[levels[k] + sum(d for b, d in batch[:n] if b == k)
                  for n in range(len(batch) + 1)] for k in range(2)]
        if min(map(min, paths)) < 0:
            rejected.append(index)
        else:
            levels = [path[-1] for path in paths]
    return [levels, rejected]


def display(ops, width):
    # Simulate by rotating the whole strip and restoring its original orientation.
    strip = '.' * width
    for delta, word in ops:
        offset = delta % width
        strip = strip[offset:] + strip[:offset]
        for start in range(0, len(word), width):
            part = word[start:start + width]
            strip = part + strip[len(part):]
    undo = -sum(delta for delta, word in ops) % width
    return strip[undo:] + strip[:undo]


def clip(frames, limit):
    if not frames:
        return []
    options = []
    for i in range(len(frames)):
        for j in range(i + 1, min(len(frames), i + limit) + 1):
            part = frames[i:j]
            switches = sum(a[0] != b[0] for a, b in zip(part, part[1:]))
            score = sum(points for camera, points in part) - 2 * switches
            options.append((-score, switches, j-i, i, j))
    return list(min(options)[-2:])


def clip_inputs():
    yield from product(vectors([[0, -1], [0, 0], [0, 2], [1, 1], [1, 3]], 4), [2, 4])
    # A longer clip with fewer cuts beats a shorter equal-score alternative.
    for limit, gap, low_first in product([4, 5, 7], [-6, -12], [False, True]):
        long = [[0, 1]] * 4
        short = [[1, 3], [2, 3]]
        left, right = (long, short) if low_first else (short, long)
        yield (left + [[1, gap]] + right, limit)


def migration(edges, count):
    # Longest executable prefix across all permutations, then lexicographically first.
    best = []
    for order in permutations(range(count)):
        done = []
        for task in order:
            if any(b == task and a not in done for a, b in edges):
                break
            done.append(task)
        if len(done) > len(best):
            best = done
    return best


def market(orders):
    units = []
    sold = []
    for price, qty in orders:
        if qty > 0:
            units.extend([(price, len(sold))] * qty)
            sold.append(0)
        else:
            units.sort()
            eligible = sum(p <= price for p, _ in units)
            n = min(eligible, -qty)
            for _, seller in units[:n]:
                sold[seller] += 1
            units = units[n:]
    return sold


CASES = [
    repair('cache_misses ops size',
           'Pages of size bytes start at multiples of the positive integer size. Initially none '
           'are cached. Each [start, count] touches abs(count) consecutive bytes starting at '
           'nonnegative start. A positive count reads and caches all touched pages. A negative '
           'count invalidates all touched pages. Return the number of newly cached pages for '
           'each read in order. Counts are nonzero. Capacity is unlimited.',
           """    cached = set()
    misses = []
    for start, count in ops:
        page = start // size
        if count < 0:
            cached.discard(page)
        else:
            pages = set(range(page, (start + count) // size + 1))
            misses.append(len(pages - cached))
            cached.update(pages)
    return misses""",
           (([[0, 1], [1, 1]], 4), [1, 0]),
           product(vectors([[0, 1], [0, 4], [1, 3], [3, 1], [4, 2], [1, -4], [2, -1]], 3),
                   [2, 3, 4]), cache),

    repair('stock_batches batches',
           'Two bins numbered 0 and 1 start at two units each. Each batch is a list of '
           '[bin, signed change] pairs applied in order. If either level goes negative even '
           'temporarily, reject the whole batch and restore both levels before the next batch. '
           'Return [[final level 0, final level 1], rejected batch indices in order]. '
           'Indices start at zero.',
           """    levels = [2, 2]
    rejected = []
    for i, batch in enumerate(batches):
        for k, delta in batch:
            levels[k] += delta
        if min(levels) < 0:
            rejected.append(i)
            levels = [2, 2]
    return [levels, rejected]""",
           (([[[0, -1]], [[1, 2]]],), [[1, 4], []]),
           product(vectors([[], [[0, 1]], [[1, -2]], [[0, -3]], [[1, 2], [0, -2]],
                            [[0, -3], [0, 4]], [[0, 2], [1, -3]], [[1, -1], [1, -1]]], 3)),
           transactions, reverse=True),

    repair('led_strip ops width',
           'A circular strip of positive integer width starts filled with dots and its cursor '
           'at index 0. For each [shift, text], move the cursor by the signed integer shift, '
           'wrapping around. Write the string text starting there toward increasing indices, '
           'wrapping as often as needed. Writing leaves the cursor where that write began. '
           'Return the final string in physical index order starting at 0.',
           """    strip = ['.'] * width
    cursor = 0
    for shift, text in ops:
        cursor = shift % width
        for c in text:
            strip[cursor] = c
            cursor = (cursor + 1) % width
    return ''.join(strip)""",
           (([[1, 'ab']], 4), '.ab.'),
           product(vectors([[0, 'A'], [1, 'xy'], [-1, 'B'], [5, ''], [-4, 'abcd'], [2, 'z']], 3),
                   [1, 2, 3, 5]), display),

    repair('highlight frames limit',
           'Frames are [camera ID, signed integer points]. Choose one nonempty contiguous '
           'clip of at most limit frames, a positive integer. Its score is total points minus '
           '2 for each adjacent camera change within the clip. Maximize score, then prefer '
           'fewer changes, then shorter length, then earlier start. Return [start, stop] '
           'with zero-based start and exclusive stop. Empty input gives [].',
           """    best = []
    score = 0
    for i in range(len(frames)):
        part = frames[i:i+limit]
        value = sum(x[1] for x in part)
        if value > score:
            best = [i, i+len(part)]
            score = value
    return best""",
           (([[1, 3], [1, 1]], 2), [0, 2]),
           clip_inputs(), clip),

    repair('migration_order edges count',
           'Migrations have integer IDs from 0 through count-1. Each [a, b] means a must '
           'finish before b. Repeated dependencies and cycles are possible. Starting with '
           'none finished, repeatedly run the smallest unfinished ID whose dependencies '
           'have all finished. Return the IDs in execution order, stopping when no remaining '
           'migration is ready. Include independent work even if a cycle blocks other jobs.',
           """    done = []
    for job in range(count):
        if all(a in done for a, b in edges if b == job):
            done.append(job)
    return done""",
           (([[0, 1]], 2), [0, 1]),
           ((edges, n) for n in range(5)
            for edges in vectors([[i, j] for i in range(n) for j in range(n)], 3 if n < 4 else 2)),
           migration),

    repair('offer_fills orders',
           'Process [price, quantity] pairs in order. Positive quantity posts that many units '
           'for sale. Negative quantity requests its magnitude in units at prices no higher '
           'than this price. Buy as many as possible from earlier remaining offers, cheapest '
           'first and earliest first on ties. Unfilled demand expires immediately. Return '
           'units sold per positive offer in posting order, including zeros. All quantities '
           'are nonzero integers and prices are positive integers.',
           """    prices = []
    sold = []
    for price, qty in orders:
        if qty > 0:
            prices.append(price)
            sold.append(0)
        elif prices and min(prices) <= price:
            sold[prices.index(min(prices))] -= qty
    return sold""",
           (([[2, 3], [2, -1]],), [1]),
           product(vectors([[1, 1], [2, 2], [1, 3], [1, -1], [2, -3], [3, -2]], 4)),
           market, reverse=True),
]
