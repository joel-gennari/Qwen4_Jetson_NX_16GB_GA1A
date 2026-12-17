"""Round 96. Export prompts only. Keep the two test banks off the device."""
from itertools import combinations, product

from quality.repair62.cases import case


def vectors(alphabet, length=5):
    for n in range(length + 1):
        for row in product(alphabet, repeat=n):
            yield list(row)


def windows(a):
    for i in range(len(a)):
        for j in range(i + 1, len(a) + 1):
            yield a[i:j]


def problem(name, contract, example, values, oracle):
    # Caller reassembles two batches then records both the answer and the input length.
    def pair(a, result):
        cut = len(a) // 2
        return ([a], result), ([a[:cut], a[cut:]], [result, len(a)])

    return case(name, name + ' xs', contract,
                f'def run(left, right):\n    return [{name}(left + right), len(left) + len(right)]',
                pair(*example)[1], (pair(a, oracle(a)) for a in values))


def open_drawers(xs):
    return sum(not any(y > x for y in xs[i+1:]) for i, x in enumerate(xs))


def orbit(xs):
    if not xs:
        return 0
    at = 0
    positions = []
    for _ in range(len(xs) + 1):
        if at in positions:
            return len(positions) - positions.index(at)
        positions.append(at)
        at = (at + xs[at]) % len(xs)


def ring(xs):
    if not xs or not any(xs):
        return len(xs)
    return max(map(len, ''.join(map(str, xs + xs)).split('1')))


def prepaid(xs):
    return min(k for k in range(1 + sum(map(abs, xs)))
               if all(k + sum(xs[:i+1]) >= 0 for i in range(len(xs))))


def coupons(xs):
    # Enumerate all divisions into consecutive groups of size one or two.
    if len(xs) < 2:
        return sum(xs)
    return min(xs[0] + coupons(xs[1:]), max(xs[:2]) + coupons(xs[2:]))


def crossing(xs):
    return sum(xs[i] + xs[k] == 2 * xs[j] for i, j, k in combinations(range(len(xs)), 3))


def delays(xs):
    return [min([j-i for j, x in enumerate(xs) if j > i and x < v], default=0)
            for i, v in enumerate(xs)]


def turns(xs):
    # Ignore plateaus before comparing directions.
    xs = [v for i, v in enumerate(xs) if not i or v != xs[i-1]]
    return sum((a-b)*(c-b) > 0 for a, b, c in zip(xs, xs[1:], xs[2:]))


def history(xs):
    return [v for i, v in enumerate(xs) if v not in xs[i+1:] and xs.count(v) > 1]


def dip(xs):
    return max([0] + [a-b for a, b in combinations(xs, 2)])


def triples():
    return vectors((-2, 0, 3))


CASES = [
    problem('open_drawers', 'Return the number of integers in xs with no strictly greater '
            'value anywhere to their right. Count ties separately.', ([3, 3, 1, 2], 3), triples(), open_drawers),
    problem('balanced', 'xs contains zeros and ones. Return the longest length of a contiguous '
            'slice having twice as many ones as zeros, or 0 if none.', ([1, 0, 1, 1], 3),
            vectors((0, 1), 8), lambda a: max((len(w) for w in windows(a) if w.count(1) == 2*w.count(0)), default=0)),
    problem('orbit', 'Start at index zero. At each step move by the signed integer at the current '
            'index, wrapping around the list. Return the length of the eventual cycle, excluding '
            'any initial path. Empty input gives 0.', ([1, 1, -1, 1], 2), vectors((-1, 0, 1, 2), 4), orbit),
    problem('coupons', 'xs lists nonnegative integer prices. Partition the whole list in order '
            'into singles and adjacent pairs. A pair costs the larger of its two prices, a single '
            'costs its own price. Return the least total cost. Empty costs 0.',
            ([1, 5, 5, 1], 7), vectors((0, 1, 5)), coupons),
    problem('ring', 'xs is a circular list of zeros and ones. Return the longest consecutive run '
            'of zeros without visiting any index twice. Empty gives 0.',
            ([0, 0, 1, 0], 3), vectors((0, 1), 8), ring),
    problem('prepaid', 'xs lists signed integer changes in order. Return the least nonnegative '
            'starting balance needed to keep the running balance nonnegative after every change.',
            ([2, -5, 7], 3), triples(), prepaid),
    problem('crossing', 'Count index triples i < j < k whose integer values form an arithmetic '
            'progression in the given order. Include constant progressions and negative steps.',
            ([4, 2, 0, 0], 2), vectors((0, 2, 4)), crossing),
    problem('delays', 'For each index return the distance to the first strictly smaller integer '
            'to its right, or 0 if none. Return a list in original order.',
            ([3, 3, 1, 2], [2, 1, 0, 0]), triples(), delays),
    problem('turns', 'Count direction changes in an integer price series. Discard zero changes '
            'before counting switches between positive and negative changes. Empty gives 0.',
            ([1, 2, 2, 0, 1], 2), triples(), turns),
    problem('history', 'Return a list of the distinct integers occurring at least twice, '
            'in order of their last occurrence, earliest last occurrence first.',
            ([2, 1, 1, 2, 3], [1, 2]), triples(), history),
    problem('dip', 'Return the largest fall from any integer reading to a strictly later reading. '
            'Return 0 if no fall is possible.', ([3, 8, 2, 11], 6), triples(), dip),
    problem('odd_sums', 'Count nonempty contiguous slices with odd integer sum. Count by '
            'position, including overlapping slices.', ([1, 2, 1], 4), triples(),
            lambda a: sum(sum(w) % 2 for w in windows(a))),
]
