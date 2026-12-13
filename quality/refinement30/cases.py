"""Trusted references for twelve private-test scoring sets. Never send to the model."""
from random import Random



def overtime(xs, k):
    return sum(max(0, sum(xs[i:i+k]) - 40) for i in range(0, len(xs), k))


def returns_due(xs, k):
    return len({x for i, x in enumerate(xs) if x > 0 and -x in xs[i+1:i+k+1]})


def promo(xs, k):
    prices = [x for x in xs if x > 0]
    return sum(min(prices[i:i+k]) for i in range(0, len(prices)-k+1, k))


def queue_peak(xs, k):
    totals = [sum(xs[:d]) for d in range(1, min(len(xs), k)+1)]
    return len(totals) - totals[::-1].index(max(totals)) if totals else 0


def restart(xs, k):
    return sum(x > 0 and max(xs[i-k:i]) <= 0 for i, x in enumerate(xs) if i >= k)


def payout(xs, k):
    sales = sorted(x for x in xs if x > 0)
    return max(0, sum(sales[-k:]) + sum(x for x in xs if x < 0))


def seating(xs, k):
    total = 0
    for x in xs:
        if total + x > k:
            break
        total += max(0, x)
    return total


def alerts(xs, k):
    return sum(x > 0 and k*x > sum(xs[i-k:i]) for i, x in enumerate(xs) if i >= k)


def bins_used(xs, k):
    return sum((x+k-1)//k for x in set(xs) if x > 0)


def spread(xs, k):
    scores = sorted(xs)
    n = len(xs) - k
    return min(scores[i+n-1] - scores[i] for i in range(k+1)) if n > 0 else 0


def campaign(xs, k):
    return next((i for i in range(len(xs)-k+1)
                 if min(xs[i:i+k]) < 0 and sum(xs[i:i+k]) > 0), -1)


def visit_gap(xs, k):
    return sum(x in xs[:i] and x not in xs[max(0, i-k):i] for i, x in enumerate(xs))


BANK = {fn.__name__: fn for fn in (overtime, returns_due, promo, queue_peak, restart, payout,
                                  seating, alerts, bins_used, spread, campaign, visit_gap)}


def fixtures():
    rng = Random(301213)
    direct = [
        ([], 3), ([1], 1), ([-5], 2), ([0, 0, 0], 1), ([45], 3), ([-3, -3, 2], 2),
        ([2, 0, 1, -2, -1], 3), ([-1, 1, -1, 1, -1], 1), ([1, -1, 1, -1], 3),
        ([1, 0, -1, 2], 1), ([2, 3, 0, 2, -2, 5], 3), ([1, 2, 2, 1, 2, 1], 2),
        ([40, 40, -20, 60, 50], 2), ([42, -5, 6, 15, 26], 3), ([34, 6, 1], 2),
        ([3, -1, 1, 4], 3), ([-3, -1, -2], 2), ([2, 0, 6, 1], 5),
        ([3, 0, -1, 2, 3, 2, -4, 9], 3), ([7, 7, 7, 7, 7], 3),
        ([2, 0, 4, -1, 1, 2, 9], 2), ([5, 0, 1, -2, 5, 1, -2], 2),
    ]
    caller = [([], 1), ([51, 43, 2, 6, 54], 2), ([2, 0, -2, 0, 2, 3], 1)]
    for pool, n in ((direct, 42), (caller, 40)):
        while len(pool) < n:
            low, high = rng.choice([(-3, 3), (-4, 9), (-15, 52)])
            pair = ([rng.randint(low, high) for _ in range(rng.randint(3, 14))], rng.randint(1, 6))
            if pair not in direct and pair not in caller:
                pool.append(pair)
    return direct + caller


def cases(fn):
    pool = fixtures()
    direct = [(args, fn(*args)) for args in pool[:42]]
    caller = [((xs, k), fn(xs[::2], k) - fn(xs[1::2], k)) for xs, k in pool[42:]]
    return direct, caller
