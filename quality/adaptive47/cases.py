"""Local reference logic, hand-scored anchors and disjoint feedback examples."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction
from functools import lru_cache
from itertools import combinations, permutations, product
from random import Random


def tabs(events):
    order, active = [], 0
    for op, doc in events:
        if op == 1:
            if doc not in order:
                order.insert(order.index(active) + 1 if order else 0, doc)
            active = doc
        elif doc in order:
            i = order.index(doc)
            order.remove(doc)
            if op == 3:
                order.insert(0, doc)
            elif doc == active:
                active = order[min(i, len(order) - 1)] if order else 0
    return active


def printers(jobs, setup):
    def duration(choices, printer):
        queue = [job for job, p in zip(jobs, choices) if printer == p]
        changes = sum(a[0] != b[0] for a, b in zip(queue, queue[1:]))
        return sum(row[printer] for row in queue) + setup * changes

    return min(max(duration(order, 1), duration(order, 2))
               for order in product((1, 2), repeat=len(jobs)))


def strip(clues, total):
    valid = 0
    for lit in combinations(range(len(clues)), total):
        if all(v < 0 or v == sum(abs(i-j) <= 1 for j in lit)
               for i, v in enumerate(clues)):
            valid += 1
    return valid


def invoice(lines, rate):
    def cents(amount):
        rounded = int(abs(Fraction(amount * rate, 100)) + Fraction(1, 2))
        return -rounded if amount < 0 else rounded

    return cents(sum(lines)) - sum(map(cents, lines))


def packets(stream, capacity):
    waiting, count = set(), 0
    for number in stream:
        if number == count + 1 or (number > count and len(waiting) < capacity):
            waiting.add(number)
        while count + 1 in waiting:
            count += 1
            waiting.remove(count)
    return count


def marquee(grid, cost):
    scores = []
    for top, bottom in combinations(range(len(grid)), 2):
        for l, r in combinations(range(len(grid[0])), 2):
            border = grid[top][l:r+1] + grid[bottom][l:r+1]
            for row in grid[top+1:bottom]:
                border.extend([row[l], row[r]])
            if -1 not in border:
                scores.append(sum(border) - len(border) * cost)
    return max(scores, default=-999)


def lineup(n, rules):
    for order in permutations(range(1, n+1)):
        for op, a, b in rules:
            gap = order.index(b) - order.index(a)
            if not (gap > 0, abs(gap) == 1, abs(gap) != 1)[op-1]:
                break
        else:
            return order[0]
    return -1


def digits(numerator, denominator, base):
    divisor = Fraction(numerator, denominator).denominator
    # Strip all factors shared with the radix before finding its order.
    while True:
        reduced = Fraction(base, divisor).denominator
        if reduced == divisor:
            break
        divisor = reduced
    if divisor == 1:
        return 0
    return next(k for k in range(1, divisor + 1) if pow(base, k, divisor) == 1)


def contest(entries):
    attempts = {}
    for time, team, problem, ok in sorted(entries, key=lambda row: row[0]):
        attempts.setdefault((team, problem), []).append((time, ok))
    ranks = {}
    for (team, problem), rows in attempts.items():
        for rejected, (time, ok) in enumerate(rows):
            if ok:
                solved, penalty = ranks.get(team, (0, 0))
                ranks[team] = (solved - 1, penalty + time + rejected * 20)
                break
    return min(ranks, key=lambda t: (*ranks[t], t), default=0)


def tickets(days, passes):
    days = sorted(set(days))

    @lru_cache(None)
    def buy(i, stock):
        if i == len(days):
            return 0
        costs = []
        # A purchase covering the first uncovered day can always start there.
        for k, (span, price, _) in enumerate(passes):
            if stock[k]:
                j = i + 1
                while j < len(days) and days[j] < days[i] + span:
                    j += 1
                left = list(stock)
                left[k] -= 1
                costs.append(price + buy(j, tuple(left)))
        return min(costs, default=float("inf"))

    cost = buy(0, tuple(row[2] for row in passes))
    return -1 if cost == float("inf") else cost


def weave(left, right, output):
    if len(left) + len(right) != len(output):
        return 0
    count = 0
    for pos in combinations(range(len(output)), len(left)):
        pattern = ''.join('L' if i in pos else 'R' for i in range(len(output)))
        if 'LLL' in pattern or 'RRR' in pattern:
            continue
        sources = {'L': iter(left), 'R': iter(right)}
        if all(target in (0, next(sources[source])) for target, source in zip(output, pattern)):
            count += 1
    return count


def climate(samples, start, end):
    if not samples:
        return -99

    def reading(t):
        if t <= samples[0][0]:
            return samples[0][1]
        for (a, x), (b, y) in zip(samples, samples[1:]):
            if t <= b:
                return x + Fraction((y - x) * (t - a), b - a)
        return samples[-1][1]

    # With integer sample times each unit interval has a constant slope.
    area = sum(reading(Fraction(2*t + 1, 2)) for t in range(start, end))
    return area // (end - start)


def decks(cards, moves):
    deck = cards[:]
    for k in moves:
        if k > 0:
            deck = deck[k:] + deck[:k][::-1]
        elif k < 0:
            deck = deck[k:] + deck[:k]
        else:
            deck = deck[1:]
    return deck[0] if deck else -1


def keypad(keys, switch):
    @lru_cache(None)
    def best(i, left, right, prev):
        if i == len(keys):
            return 0
        target = keys[i]
        costs = []
        if target < right:
            costs.append(abs(left - target) + switch * (prev == 2) + best(i+1, target, right, 1))
        if target > left:
            costs.append(abs(right - target) + switch * (prev == 1) + best(i+1, left, target, 2))
        return min(costs)

    return best(0, 0, 9, 0)


def claims(n, statements, count):
    valid = []
    for red in combinations(range(1, n+1), count):
        if all(((subject in red) == color) == (speaker in red)
               for speaker, subject, color in statements):
            valid.append(set(red))
    return len(set.intersection(*valid)) if valid else -1


def bells(clocks, quiet, now):
    strikes = Counter(t for first, step in clocks for t in range(first, 121, step))
    for start, end in quiet:
        for t in range(start, end):
            strikes.pop(t, None)
    return min((t for t, n in strikes.items() if t >= now and n >= 2), default=-1)


BANK = {
    'tabs': (tabs, [
        ([[]], 0), ([[[1,3],[2,3]]], 0), ([[[1,2],[1,6],[1,2],[1,5],[2,5]]], 6)]),
    'printers': (printers, [
        ([[], 0], 0), ([[[2,8,4]], 8], 4), ([[[1,1,9],[2,1,4]], 7], 4)]),
    'strip': (strip, [
        ([[1], 1], 1), ([[2], 1], 0), ([[-1]*10, 5], 252)]),
    'invoice': (invoice, [
        ([[], 100], 0), ([[-1,-1], 50], 1), ([[3,3,3], 10], 1)]),
    'packets': (packets, [
        ([[], 0], 0), ([[2,1,3], 0], 1), ([[3,2,1,2], 1], 3)]),
    'marquee': (marquee, [
        ([[[9]], 0], -999), ([[[0,0],[0,0]], 6], -24),
        ([[[1,1,1],[1,-1,1],[1,1,1]], 0], 8)]),
    'lineup': (lineup, [
        ([2, []], 1), ([2, [[3,1,2]]], -1), ([3, [[1,3,2],[1,2,1]]], 3)]),
    'digits': (digits, [
        ([0, 77, 12], 0), ([1, 7, 10], 6), ([-3, 12, 2], 0), ([1, 6, 10], 1)]),
    'contest': (contest, [
        ([[]], 0), ([[[0,4,1,1],[0,1,2,1]]], 1),
        ([[[5,1,1,1],[4,1,1,0],[24,3,2,1]]], 3)]),
    'tickets': (tickets, [
        ([[], []], 0), ([[8], []], -1), ([[4,3,2], [[2,4,1],[1,3,2]]], 7)]),
    'weave': (weave, [
        ([[], [], []], 1), ([[1,1,1], [], [0,0,0]], 0),
        ([[2,2], [2,2], [2,2,2,2]], 6)]),
    'climate': (climate, [
        ([[], 0, 1], -99), ([[[0,-1],[2,0]], 0, 2], -1),
        ([[[1,6],[3,0]], 0, 6], 2)]),
    'decks': (decks, [
        ([[], []], -1), ([[0], [0,1]], -1), ([[1,2,3], [5,-2]], 2)]),
    'keypad': (keypad, [
        ([[], 7], 0), ([[0,9,0], 8], 16), ([[4,5], 8], 5)]),
    'claims': (claims, [
        ([1, [], 1], 1), ([2, [[1,1,0]], 0], -1),
        ([3, [[1,2,1]], 1], 1)]),
    'bells': (bells, [
        ([[], [], 0], -1), ([[[0,12],[0,15]], [], 61], 120),
        ([[[3,1],[3,1]], [[0,121]], 0], -1)]),
}


# Visible expectations are written by hand and checked against the oracles.
PUBLIC = {
    'tabs': [
        ([[[1,4],[1,6],[1,4],[2,4]]], 6),
        ([[[1,3],[1,8],[2,8]]], 3),
        ([[[1,5],[1,1],[1,3],[3,3],[2,3]]], 5),
        ([[[1,7],[1,2],[3,7],[3,5],[2,7]]], 2),
        ([[[2,6],[1,4],[1,4],[2,4]]], 0)],
    'printers': [
        ([[[1,2,9],[2,2,9],[1,2,9]], 4], 9),
        ([[[1,2,8],[2,8,2],[1,2,8]], 8], 4),
        ([[[2,3,3],[2,4,4],[2,5,5]], 3], 7),
        ([[[1,4,2],[2,5,2],[2,4,1]], 0], 4),
        ([[], 6], 0)],
    'strip': [
        ([[1,-1,-1,1], 2], 4), ([[1,2,1], 2], 1),
        ([[3,-1,-1], 3], 0), ([[-1,0,-1,-1], 1], 1),
        ([[-1]*5, 0], 1)],
    'invoice': [
        ([[1,1,1], 50], -1), ([[-5,-5], 10], 1),
        ([[9,-8,9], 5], 1), ([[500,-499,1], 100], 0),
        ([[25,25,25,25], 2], -2)],
    'packets': [
        ([[2,3,1], 2], 3), ([[2,3,1], 1], 2),
        ([[4,4,2,1,3], 2], 4), ([[2,1,1,2], 0], 2), ([[3,2,2], 4], 0)],
    'marquee': [
        ([[[9,0,9],[9,-1,9],[9,0,9]], 1], 46),
        ([[[9,9,0],[9,9,0]], 4], 20),
        ([[[3,2],[1,2]], 3], -4),
        ([[[4,5],[-1,4]], 0], -999),
        ([[[1,2],[3,4],[5,6]], 0], 21)],
    'lineup': [
        ([3, [[1,2,1],[2,1,3]]], 2),
        ([4, [[3,1,2],[3,1,3],[3,1,4]]], -1),
        ([3, [[1,1,2],[1,2,3],[2,1,3]]], -1),
        ([4, [[2,1,2],[2,1,3]]], 2),
        ([5, [[3,1,5],[3,1,5]]], 1)],
    'digits': [
        ([1, 8, 10], 0), ([-7, 12, 10], 1), ([3, 21, 2], 3),
        ([11, 10, 3], 4), ([35, 5, 12], 0)],
    'contest': [
        ([[[60,2,1,1],[20,1,1,1],[75,2,4,1]]], 2),
        ([[[10,2,2,1],[5,2,3,0],[12,1,1,1]]], 2),
        ([[[3,4,1,0],[3,4,1,1],[9,3,3,1]]], 3),
        ([[[25,5,2,1],[25,5,2,0],[25,1,4,1]]], 1),
        ([[[90,1,2,0]]], 0)],
    'tickets': [
        ([[3,1,1,2], [[3,8,1],[1,2,2]]], 8),
        ([[1,4], [[3,5,1]]], -1),
        ([[3,7,8], [[2,4,1],[1,3,1]]], 7),
        ([[1,6], [[1,2,1],[1,2,1],[7,1,0]]], 4),
        ([[], [[4,5,1]]], 0)],
    'weave': [
        ([[1,1,1], [1], [1,1,1,1]], 2),
        ([[1,2], [2], [0,2,0]], 2),
        ([[2], [3], [3,2]], 1),
        ([[], [1,2], [1]], 0),
        ([[1,2], [3,3], [0,0,0,0]], 6)],
    'climate': [
        ([[[0,-5],[4,1]], 1, 2], -3),
        ([[[2,10],[4,0],[6,4]], 1, 7], 4),
        ([[[9,-6]], 2, 7], -6),
        ([[[0,1],[3,2],[6,3]], 0, 6], 2),
        ([[], 1, 30], -99)],
    'decks': [
        ([[1,2,3,4], [2,0,0]], 2), ([[1,2,3,4], [-2]], 3),
        ([[3,5,8], [12,-12]], 8), ([[0,7], [0,0,-4]], -1),
        ([[8,5,5,0], [-1,2,1]], 5)],
    'keypad': [
        ([[1,8], 7], 8), ([[2,7], 1], 5), ([[0,0,9,9], 5], 5),
        ([[0,8,0], 8], 16), ([[3,6,3,6], 0], 6)],
    'claims': [
        ([3, [[1,2,0]], 2], 1), ([3, [[1,2,1],[2,3,1]], 2], -1),
        ([4, [[2,2,1]], 2], 0), ([2, [[1,1,0]], 1], -1),
        ([4, [[1,2,1],[1,3,0]], 3], 3)],
    'bells': [
        ([[[1,3],[2,4]], [], 0], 10),
        ([[[0,5],[0,5]], [[5,10]], 2], 10),
        ([[[40,2],[0,2],[3,2]], [[42,45],[40,44]], 0], 46),
        ([[[1,2]], [], 80], -1),
        ([[[0,2],[0,3]], [[0,120]], 120], 120)],
}


def sample(key, rng):
    rand, pick = rng.randint, rng.choice
    if key == 'tabs':
        events = []
        for _ in range(rand(5, 24)):
            doc = rand(1, 8) if not events or rand(0, 2) else pick(events)[1]
            events.append([pick([1,1,2,2,3]), doc])
        return [events]
    if key == 'printers':
        return [[[rand(1, 3), rand(1, 15), rand(1, 15)] for _ in range(rand(2, 10))], rand(0, 8)]
    if key == 'strip':
        n = rand(3, 10)
        bits = [rand(0, 1) for _ in range(n)]
        clues = [sum(bits[max(i-1, 0):i+2]) if rand(0, 1) else -1 for i in range(n)]
        if rand(0, 3) == 0:
            clues[rand(0, n-1)] = rand(0, 3)
        return [clues, sum(bits)]
    if key == 'invoice':
        rate = pick([2, 5, 10, 25, 33, 50, 75, rand(0, 100)])
        return [[rand(-500, 500) for _ in range(rand(2, 18))], rate]
    if key == 'packets':
        n = rand(4, 16)
        stream = list(range(1, n+1)) + [rand(1, n) for _ in range(rand(0, 12))]
        rng.shuffle(stream)
        return [stream, rand(0, 6)]
    if key == 'marquee':
        width = rand(2, 6)
        values = list(range(10)) + [-1] * rand(0, 5)
        return [[[pick(values) for _ in range(width)] for _ in range(rand(2, 6))], rand(0, 6)]
    if key == 'lineup':
        n = rand(3, 6)
        order = rng.sample(range(1, n+1), n)
        rules = []
        for _ in range(rand(2, 12)):
            i, j = sorted(rng.sample(range(n), 2))
            op = pick([1, 2 if j == i+1 else 3])
            if op != 1 and rand(0, 1):
                i, j = j, i
            rules.append([op, order[i], order[j]])
        if rand(0, 3) == 0:
            rules[-1][0] = rand(1, 3)
        return [n, rules]
    if key == 'digits':
        return [rand(-120, 120), rand(1, 80), rand(2, 12)]
    if key == 'contest':
        teams, tasks = rand(2, 5), rand(1, 4)
        return [[[rand(0, 12)*7, rand(1, teams), rand(1, tasks), rand(0, 1)]
                 for _ in range(rand(4, 24))]]
    if key == 'tickets':
        days = [rand(1, 20) for _ in range(rand(2, 9))]
        offers = [[rand(1, 7), rand(1, 20), rand(0, 2)] for _ in range(rand(2, 4))]
        return [days, offers]
    if key == 'weave':
        tracks = [[], []]
        pattern, output = [], []
        for _ in range(rand(2, 12)):
            choices = [i for i in (0, 1) if len(tracks[i]) < 6 and pattern[-2:] != [i, i]]
            if not choices:
                break
            channel, note = pick(choices), rand(1, 3)
            pattern.append(channel)
            tracks[channel].append(note)
            output.append(pick([0, note]))
        if rand(0, 3) == 0:
            output[rand(0, len(output)-1)] = rand(1, 3)
        return tracks + [output]
    if key == 'climate':
        samples = [[t, rand(-20, 40)] for t in sorted(rng.sample(range(31), rand(2, 9)))]
        return [samples, *sorted(rng.sample(range(31), 2))]
    if key == 'decks':
        n = rand(2, 12)
        cards = [rand(0, 9) for _ in range(n)]
        return [cards, [pick([0, rand(-n, n), rand(-12, 12)]) for _ in range(rand(2, 16))]]
    if key == 'keypad':
        return [[rand(0, 9) for _ in range(rand(3, 11))], rand(0, 8)]
    if key == 'claims':
        n = rand(3, 9)
        colors = [rand(0, 1) for _ in range(n)]
        statements = []
        for _ in range(rand(1, 16)):
            a, b = rand(1, n), rand(1, n)
            statements.append([a, b, int(colors[a-1] == colors[b-1])])
        if rand(0, 3) == 0:
            statements[-1][2] ^= 1
        return [n, statements, sum(colors)]
    if key == 'bells':
        clocks = [[rand(0, 100), rand(1, 16)] for _ in range(rand(2, 8))]
        quiet = [[t, min(t+rand(0, 25), 121)]
                 for t in (rand(0, 120) for _ in range(rand(0, 6)))]
        return [clocks, quiet, rand(0, 120)]
    raise KeyError(key)


def cases(key):
    oracle, anchors = BANK[key]
    rows = [[deepcopy(args), expected] for args, expected in anchors]
    visible = [args for args, _ in PUBLIC[key]]
    rng = Random('adaptive47-' + key)
    while len(rows) < 64:
        args = sample(key, rng)
        if args not in visible and all(args != earlier for earlier, _ in rows):
            rows.append([args, oracle(*args)])
    return rows


def examples(key):
    return [[deepcopy(args), expected] for args, expected in PUBLIC[key]]
