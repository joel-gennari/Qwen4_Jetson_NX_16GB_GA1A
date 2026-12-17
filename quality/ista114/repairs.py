"""Unused Python repairs for checking early exit on two-file projects."""
from itertools import product

from quality.ista110.repairs import repair, vectors


def leases(events, count):
    accepted = []
    result = []
    for time, user, life in events:
        active = {u: slot for until, u, slot in accepted if until > time}
        slot = active.get(user, min(set(range(count)) - set(active.values()), default=-1))
        result.append(slot)
        if slot >= 0:
            accepted = [item for item in accepted if item[1] != user]
            accepted.append((time + life, user, slot))
    return result


def history(commands):
    past = ['']
    future = []
    for op in commands:
        if op == '<':
            if len(past) > 1:
                future.append(past.pop())
        elif op == '>':
            if future:
                past.append(future.pop())
        else:
            past.append(past[-1] + op)
            future = []
    return [past[-1], len(future)]


def book(jobs):
    valid = []
    for flags in product((False, True), repeat=len(jobs)):
        ids = [i for i, take in enumerate(flags) if take]
        ticks = [t for i in ids for t in range(*jobs[i][:2])]
        if len(set(ticks)) == len(ticks):
            valid.append((-sum(jobs[i][2] for i in ids), len(ids), ids))
    return min(valid)[2]


def expand(tokens):
    result = ''
    while tokens:
        if tokens[:3] == ['a', 'b', 'b']:
            result += 'ab'
            tokens = tokens[3:]
        elif tokens[:2] == ['a', 'b']:
            result += 'x'
            tokens = tokens[2:]
        elif tokens[:2] == ['b', 'a']:
            tokens = tokens[2:]
        else:
            result += tokens[0]
            tokens = tokens[1:]
    return result


def podium(scores, limit):
    ids = sorted(set(i for i, _ in scores))
    best = {i: max(v for j, v in scores if j == i) for i in ids}
    ranks = [[1 + sum(v > best[i] for v in best.values()), i] for i in ids]
    return sorted([r for r in ranks if r[0] <= limit])


def areas(heights):
    volume = 0
    for level in range(1, max(heights, default=0) + 1):
        occupied = [i for i, h in enumerate(heights) if h >= level]
        volume += occupied[-1] - occupied[0] + 1 - len(occupied)
    return volume


CASES = [
    repair('slot_ids events count',
           'Slots 0 through count-1 start free. Events [time, user, life] arrive in '
           'nondecreasing integer time order. Before each event expire all leases ending '
           'at or before time. An active user keeps their slot, otherwise assign the lowest '
           'free slot. In both cases set the end to time + life, even if earlier than before. '
           'If full for a new user, reject without changes. Return the assigned slot or -1 '
           'for each event in order. Users are integers and life is positive.',
           """    slots = {}
    out = []
    for t, user, life in events:
        if user not in slots and len(slots) < count:
            slots[user] = len(slots)
        out.append(slots.get(user, -1))
    return out""",
           (([[0, 1, 4], [1, 2, 3]], 2), [0, 1]),
           ((sorted(events, key=lambda e:e[0]), count)
            for events, count in product(vectors([[0, 1, 4], [1, 1, 1], [1, 2, 2],
                                                  [2, 3, 1], [3, 1, 3], [3, 2, 2]], 4), [1, 2])), leases),
    repair('edit_log commands',
           'Start with empty text. A lowercase letter appends itself as one edit. '
           'The command < undoes the most recent applied edit. The command > redoes '
           'the last undone edit. Ignore unavailable undo or redo. Appending a letter '
           'discards all redo options. Return [final text, number of edits still redoable].',
           """    text = ''
    count = 0
    for c in commands:
        if c == '<':
            text = text[:-1]
            count += 1
        elif c != '>':
            text += c
    return [text, count]""",
           ((['a', 'b', '<'],), ['a', 1]),
           product(vectors(['a', 'b', '<', '>'], 5)), history, reverse=True),
    repair('choose_jobs jobs',
           'Each job is [start, end, value] with nonnegative integer start strictly below '
           'end and signed integer value. Choose any subset of nonoverlapping jobs. End '
           'points are exclusive. Maximize total value, then minimize job count, then '
           'choose the lexicographically smallest list of original indices sorted ascending. '
           'Return that list. Indices are zero based. At most eight jobs.',
           """    chosen = []
    end = 0
    for i, job in enumerate(jobs):
        if job[0] >= end:
            chosen.append(i)
            end = job[1]
    return chosen""",
           (([[0, 2, 3], [2, 3, 1]],), [0, 1]),
           product(vectors([[0, 1, 2], [1, 3, 2], [0, 3, 4], [0, 2, 3],
                            [2, 4, 1], [3, 5, -1], [3, 4, 0]], 4)), book),
    repair('rewrite tokens',
           'Scan a list of single lowercase letters left to right. At each position '
           'consume the longest matching rule or copy one letter when none matches. '
           'Rules replace abb with ab, ab with x, and ba with the empty string. '
           'Never rescan output. Return the resulting string.',
           """    out = ''
    for i, c in enumerate(tokens):
        if tokens[i:i+2] == ['a', 'b']:
            out += 'x'
        elif i == 0 or tokens[i-1] != 'a':
            out += c
    return out""",
           ((['a', 'b'],), 'x'), product(vectors(['a', 'b', 'c'], 6)), expand, reverse=True),
    repair('standings scores limit',
           'Each [player, points] records an integer player ID and signed integer score. '
           'Keep only the highest score per player. Rank is one plus the number of players '
           'with strictly higher retained scores. Return [rank, player] pairs with rank '
           'at most limit, sorted by increasing rank then increasing player ID.',
           """    result = []
    for i, row in enumerate(sorted(scores, key=lambda r: -r[1])):
        if i < limit:
            result.append([i+1, row[0]])
    return result""",
           (([[1, 5], [2, 2]], 2), [[1, 1], [2, 2]]),
           product(vectors([[1, -2], [2, -2], [2, 1], [3, 1], [1, 0]], 4), [1, 2, 3]), podium),
    repair('rain_units heights',
           'A cross-section has adjacent solid columns of width one, with nonnegative '
           'integer heights. Rain fills all depressions. Water above a column can escape '
           'to either open end if no wall blocks it at that level. Return the total '
           'number of water units remaining between columns.',
           """    total = 0
    for i in range(1, len(heights)-1):
        total += max(0, min(heights[i-1], heights[i+1]) - heights[i])
    return total""",
           (([2, 0, 2],), 2), product(vectors([0, 1, 3, 4], 5)), areas, reverse=True),
]

PROBES = {
    'slot_ids': [([[[0, 4, 9], [1, 4, 1], [2, 8, 2]], 1], [0, 0, 0]),
                 ([[[2, 5, 1], [2, 6, 9], [4, 6, 5], [4, 7, 2]], 2], [0, 1, 1, 0])],
    'edit_log': [([list('xy<<>z>')], ['xz', 0]), ([list('<z<<')], ['', 1])],
    'choose_jobs': [([[[2, 4, 5], [0, 2, 3], [0, 4, 8]]], [2]),
                    ([[[4, 6, 2], [1, 5, 2], [0, 4, 4]]], [0, 2])],
    'rewrite': [([list('abbzba')], 'abz'), ([list('abababb')], 'xxab')],
    'standings': [([[[8, -1], [2, -1], [3, -2]], 2], [[1, 2], [1, 8]]),
                  ([[[4, 5], [4, 1], [7, 3]], 3], [[1, 4], [2, 7]])],
    'rain_units': [([[5, 0, 1, 0, 3]], 8), ([[0, 5, 2, 1, 6, 1]], 7)],
}
