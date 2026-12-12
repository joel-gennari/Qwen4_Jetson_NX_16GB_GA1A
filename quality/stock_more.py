"""Seeded additional allocation cases, independent of any model responses."""
from collections import Counter, defaultdict
import random

if __package__:
    from . import inventory
else:
    import inventory


SEED = 20261212


def _reference(lots, orders, day):
    """Represent every available unit by its lot ID, in consumption order."""
    if any(len({row[0] for row in rows}) != len(rows) for rows in (lots, orders)):
        return None
    if any(not 0 <= held <= stock for _, _, _, stock, held in lots):
        return None
    if any(not lines or min(q for _, q in lines) <= 0 for _, _, lines in orders):
        return None

    left = {lot: stock for lot, _, _, stock, _ in lots}
    supply = defaultdict(list)
    for lot, sku, expiry, stock, held in sorted(lots, key=lambda row: (row[2], row[0])):
        if expiry > day:
            supply[sku].extend([lot] * (stock - held))
    filled, rejected = {}, []
    for oid, _, lines in sorted(orders, key=lambda row: (-row[1], row[0])):
        demand = Counter(sku for sku, q in lines for _ in range(q))
        if any(len(supply[sku]) < q for sku, q in demand.items()):
            rejected.append(oid)
            continue
        taken = Counter(supply[sku].pop(0) for sku in demand.elements())
        filled[oid] = dict(taken)
        for lot, qty in taken.items():
            left[lot] -= qty
    return {"filled": filled, "rejected": rejected, "left": left}


def _sample(rng, i):
    day = rng.randint(1, 30)
    skus = ["x", "X", "ab", "ba"][:rng.randint(1, 4)]
    # Same ID pool for both namespaces, including lexical vs numeric ties.
    ids = ["k1", "k10", "k2", "K", "b", "a", "z", "Z"]
    lots, orders = [], []
    for lot in rng.sample(ids, rng.randint(2, 8)):
        stock = rng.randint(0, 9)
        expiry = day + rng.choice([-1, 0, 1, 1, 2, 3])
        lots.append([lot, rng.choice(skus), expiry, stock, rng.randint(0, stock)])
    for oid in rng.sample(ids, rng.randint(2, 6)):
        lines = [[rng.choice(skus), rng.randint(1, 4)] for _ in range(rng.randint(1, 3))]
        orders.append([oid, rng.randint(-1, 1), lines])

    mode = i % 10
    if mode == 0:
        # Same expiry, repeated lines, split draws and a fully held lot.
        lots[0][1:] = ["x", day+1, 3, 1]
        lots[1][1:] = ["x", day+1, 4, 1]
        for row in lots[2:]:
            row[4] = row[3]
        orders[0][1:] = [4, [["x", 1], ["x", 4]]]
    elif mode == 1:
        # An impossible second line must leave enough for the next order.
        lots[0][1:] = ["x", day+1, 4, 0]
        orders[0][1:] = [4, [["x", 4], ["missing", 1]]]
        orders[1][1:] = [3, [["x", 4]]]
    elif mode == 2:
        # Exact capacity for all lines in a single shared lot.
        for row in orders:
            row[2] = [["x", rng.randint(1, 3)]]
        lots[0][1:] = ["x", day+2, sum(row[2][0][1] for row in orders), 0]
    elif mode == 3:
        for row in orders:
            row[1] = -1
            row[2] = [["x", 1]]
        lots[0][1:] = ["x", day+1, 2, 1]
        for row in lots[1:]:
            row[2] = day
    elif mode == 4:
        lots[0][1:] = ["X", day+1, 5, 0]
        orders[0][1:] = [3, [["X", 2]]]
        orders[1][1:] = [2, [["x", 2]]]
    elif mode == 5:
        if i % 20 == 5:
            lots = []
        else:
            orders = []
    elif mode == 6:
        lots[0][1:] = ["x", day+3, 2, 0]
        lots[1][1:] = ["X", day+2, 3, 1]
        orders[0][1:] = [4, [["x", 2], ["X", 2]]]
    elif mode == 9:
        error = (i // 10) % 8
        if error == 0:
            lots[-1][0] = lots[0][0]
        elif error == 1:
            orders[-1][0] = orders[0][0]
        elif error == 2:
            lots[-1][4] = lots[-1][3] + 1
        elif error == 3:
            lots[-1][4] = -1
        elif error == 4:
            lots[-1][3] = -1
        elif error == 5:
            orders[-1][2] = []
        else:
            orders[-1][2] = [["missing", 1], ["x", 6-error]]
    rng.shuffle(lots)
    rng.shuffle(orders)
    return lots, orders, day


def cases():
    fixed = inventory.cases()
    assert len(fixed) == 16
    for number, (args, expected) in enumerate(fixed):
        assert _reference(*args) == expected, number
    rng = random.Random(SEED)
    out = []
    for i in range(120):
        args = _sample(rng, i)
        out.append((args, _reference(*args)))
    assert sum(expected is None for _, expected in out) == 12
    return out
