"""Six authored repairs. Only tasks() output may be sent to the model."""
from fractions import Fraction
from itertools import combinations, product
import json
from pathlib import Path

from quality.ista110.plan import digest, schedule, signature
from quality.ista110.repairs import repair, vectors


def pulses(states, rounds):
    for _ in range(rounds):
        left = states[-1:] + states[:-1]
        right = states[1:] + states[:1]
        states = [(v + 1) % 3 if (v + 1) % 3 in (a, b) else v
                  for a, v, b in zip(left, states, right)]
    return states


def shares(weights, cents):
    quota = [Fraction(w * cents, sum(weights)) for w in weights]
    paid = list(map(int, quota))
    for _ in range(cents - sum(paid)):
        i = max(range(len(paid)), key=lambda j: quota[j] - paid[j])
        paid[i] += 1
    return paid


def travel(days):
    # A three-day pass may always be moved to its first covered travel day.
    used = set(days)
    return min(5 * len(starts) + 2 * len(used - {s + d for s in starts for d in range(3)})
               for n in range(len(used) + 1) for starts in combinations(used, n))


def dial(marks, size):
    def distance(a, b):
        return min((a - b) % size, (b - a) % size)
    cost, pos = min((sum(distance(m, p) for m in marks), p) for p in range(size))
    return [pos, cost]


def relays(edges, hops):
    # Enumerate walks with repetitions, including the length-zero walk.
    paths = [(0,)]
    for _ in range(hops):
        paths = [p + (b,) for p in paths for a, b in edges if a == p[-1]]
    return sorted({p[-1] for p in paths})


def dice(sides, goal):
    rolls = product(*(range(1, n + 1) for n in sides))
    return sum(sum(row) == goal for row in rolls)


BANK = [
    repair('pulse_ring states rounds',
           'Lamps form a ring. Each state is 0, 1 or 2. In each round a lamp advances '
           'to its successor (0 to 1, 1 to 2, 2 to 0) if at least one of its two immediate '
           'neighbors has that successor state at the start of the round. Otherwise it stays put. '
           'All lamps change simultaneously. Return the states in their original positions '
           'after the given number of rounds (a nonnegative integer). Empty input gives [].',
           """    out = states[:]
    for step in range(rounds):
        for i in range(len(out)):
            if out[i-1] == out[i] + 1:
                out[i] += 1
    return out""",
           (([1, 2, 2], 1), [2, 2, 2]),
           product(vectors(range(3), 5), [0, 1, 2, 5]), pulses),

    repair('divide_cents weights cents',
           'Distribute a nonnegative integer number of cents among recipients in proportion '
           'to their nonnegative integer weights. At least one weight is positive. Give each '
           'recipient the floor of their exact quota, then give the leftover cents one each '
           'in decreasing order of fractional remainder. Break ties by earlier input position. '
           'Return the integer payouts in original order.',
           """    total = sum(weights)
    amounts = [w * cents // total for w in weights]
    amounts[0] += cents - sum(amounts)
    return amounts""",
           (([1, 1, 1], 4), [2, 1, 1]),
           product((v for v in vectors([0, 1, 2, 5], 4) if any(v)), [0, 1, 2, 5, 17]), shares),

    repair('pass_price days',
           'Travel days are nonnegative integers in arbitrary order, possibly repeated. '
           'A single day ticket costs 2. A pass covering three consecutive calendar days '
           'including its start day costs 5. Either ticket covers unlimited trips during '
           'its validity. Tickets can start on any day. Return the minimum total cost to cover '
           'every trip, or zero for no trips.',
           """    pending = sorted(days)
    cost = 0
    while pending:
        start = pending[0]
        cost += 5
        pending = [day for day in pending if day > start + 3]
    return cost""",
           (([2, 3, 4],), 5),
           product(vectors([0, 1, 2, 3, 4, 6], 4)), travel, reverse=True),

    repair('dial_target marks size',
           'A circular dial has size equally spaced positions numbered 0 through size-1, '
           'where size is a positive integer at most 30. Each pointer starts at its listed '
           'position in marks. Moving one pointer one step in either direction costs 1 and '
           'wraps around. Find a single position for all pointers minimizing total movement. '
           'Count repeated pointers separately. Return [position, total cost], choosing the '
           'smallest position on ties. No pointers gives [0, 0].',
           """    if not marks:
        return [0, 0]
    target = sorted(marks)[len(marks)//2]
    return [target, sum(abs(x - target) for x in marks)]""",
           (([2, 3, 4], 9), [3, 2]),
           ((v, n) for n in [1, 4, 5, 9] for v in vectors(sorted({0, 1 % n, n // 2, n - 1}), 4)),
           dial),

    repair('relay_ends edges hops',
           'A signal starts at node 0. Each [a, b] is a directed link from integer node a to b. '
           'Each step must follow one link. Repeated links, self links and cycles are allowed '
           'and nodes can be revisited. Return the sorted list of distinct nodes reachable '
           'in exactly hops steps. hops is nonnegative and zero steps leaves the signal at 0.',
           """    seen = {0}
    for step in range(hops):
        for a, b in edges:
            if a in seen:
                seen.add(b)
    return sorted(seen)""",
           (([[0, 0], [0, 1]], 1), [0, 1]),
           product(vectors([[0, 0], [0, 1], [1, 0], [1, 2], [2, 1], [0, 3]], 3),
                   [0, 1, 2, 3, 5]), relays, reverse=True),

    repair('roll_count sides goal',
           'Each entry n in sides specifies one die numbered 1 through n. All entries '
           'are positive integers. Roll every die once. Return the number of ordered '
           'outcomes summing to the nonnegative integer goal. Dice at different list '
           'positions are distinct even with equal side counts. With no dice there '
           'is exactly one outcome and its sum is zero.',
           """    totals = {0}
    for n in sides:
        totals = {old + face for old in totals for face in range(1, n+1)}
    return int(goal in totals)""",
           (([2, 3], 2), 1),
           product(vectors([1, 2, 4], 5), [0, 1, 2, 3, 4, 6, 8, 12, 17]), dice)
]


def freeze():
    return dict(bank=signature(BANK), prompts=digest(json.dumps(schedule(BANK, ('guided512',)))),
                unit=sum(len(c.checks) for c in BANK), caller=sum(len(c.caller_checks) for c in BANK))


def cases():
    if freeze() != json.loads(Path(__file__).with_name('freeze.json').read_text()):
        raise ValueError('Round 134 bank changed')
    return {c.id: c for c in BANK}


def tasks():
    return schedule(cases().values(), ('guided512',))
