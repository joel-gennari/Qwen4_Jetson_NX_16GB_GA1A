"""Local grading oracles, independent hand anchors and disjoint feedback inputs."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import combinations, groupby, pairwise
from random import Random

BIG = 2**58 + 1


def gallery(shows, limit):
    ordered = sorted(shows)

    @lru_cache(None)
    def income(after, theme, left):
        return max([0] + [fee + income(end, kind, left-1)
                         for start, end, kind, fee in ordered
                         if left and start >= after and theme != kind])

    return income(0, None, limit)


def shelf(actions, seats):
    seen, pins, failed = {}, set(), 0
    for time, (op, key) in enumerate(actions):
        if op == 1:
            if key not in seen:
                failed += 1
                if len(seen) == seats:
                    free = set(seen) - pins
                    if not free:
                        continue
                    del seen[min(free, key=seen.get)]
            seen[key] = time
        elif op == 2 and key in seen:
            pins.add(key)
        else:
            pins.discard(key)
    return failed


def crossing(heights, stride):
    @lru_cache(None)
    def cost(i, free):
        if i >= len(heights) or heights[i] == -1:
            return float('inf')
        if i == len(heights)-1:
            return 0
        options = [abs(heights[i]-heights[j]) + cost(j, free)
                   for j in range(i+1, min(i+stride+1, len(heights)))]
        if free:
            options.append(cost(i+stride+1, False))
        return min(options, default=float('inf'))

    result = cost(0, True)
    return -1 if result == float('inf') else result


def gradient(points, gap):
    options = []
    for i, (x, y) in enumerate(points):
        for u, v in points[i+1:]:
            if u-x >= gap:
                options.append((Fraction(v-y, u-x), x-u, -i-1))
    return -max(options)[2] if options else 0


def quarry(grid):
    @lru_cache(None)
    def ways(r, c, due):
        if r < 0 or c < 0 or grid[r][c] < 0 or due < 0:
            return 0
        due -= grid[r][c]
        if r == c == 0:
            return int(due == 0)
        return ways(r-1, c, due) + ways(r, c-1, due)

    return ways(len(grid)-1, len(grid[0])-1, 1)


def radio(n, log):
    edges = Counter()
    result = 0
    for op, a, b in log:
        pair = tuple(sorted((a, b)))
        if op == 1:
            edges[pair] += 1
        elif op == 2:
            edges[pair] = max(0, edges[pair]-1)
        else:
            heard = {a}
            while True:
                expanded = heard.union(*(e for e, count in edges.items() if count and heard.intersection(e)))
                if heard == expanded:
                    break
                heard = expanded
            result += len(heard)-1
    return result


def bubbles(colors, threshold):
    rounds = 0
    while True:
        groups = [list(g) for _, g in groupby(colors)]
        remaining = [x for g in groups if len(g) < threshold for x in g]
        if colors == remaining:
            return rounds
        colors = remaining
        rounds += 1


def rotor(targets, size, penalty):
    old = 0
    cw = ccw = 0
    for new in targets:
        if new != old:
            cw, ccw = (min(cw, ccw+penalty) + (new-old) % size,
                       min(ccw, cw+penalty) + (old-new) % size)
            old = new
    return min(cw, ccw)


def switchback(levels, delta):
    @lru_cache(None)
    def length(i, sign):
        return 1 + max((length(j, -sign) for j in range(i+1, len(levels))
                        if sign * (levels[j]-levels[i]) >= delta), default=0)

    return max((length(i, sign) for i in range(len(levels)) for sign in (1,-1)), default=0)


def locker(actions, size):
    occupied = {}
    result = 0
    for who, start in actions:
        if start == -1:
            occupied.pop(who, None)
        else:
            if who not in occupied:
                options = set(range(size)) - set(occupied.values())
                if options:
                    occupied[who] = min(options, key=lambda i: (i-start) % size)
            result = occupied.get(who, -1) + 1
    return result


def posters(rects):
    area = 0
    for lo, hi in pairwise(sorted({x for row in rects for x in row[::2]})):
        edges = sorted(y for l, b, r, t in rects if l <= lo < r for y in (b, t))
        area += (hi-lo) * sum(b-a for a,b in zip(edges[::2], edges[1::2]))
    return area


def studio(lengths, seconds, rewind):
    result = 0
    for start in range(len(lengths)):
        for end in range(start+1, len(lengths)+1):
            clip = lengths[start:end]
            if sum(clip) <= seconds:
                result = max(result, len(clip))
            elif sum(clip)-max(clip)+rewind <= seconds:
                result = max(result, len(clip)-1)
    return result


# Manually computed fixtures anchor the hidden bank.
BANK = {
    'gallery': (gallery, [
        ([[], 2], 0), ([[[2, 4, 1, 8], [0, 2, 1, 6]], 2], 8),
        ([[[0, 1, 2, BIG], [1, 2, 1, -1], [2, 3, 2, 3]], 3], BIG+2),
        ([[[0, 4, 2, 5]], 0], 0), ([[[0, 3, 2, -1]], 1], 0)]),
    'shelf': (shelf, [
        ([[], 1], 0), ([[[1, 1], [2, 1], [1, 2], [1, 2], [1, 1]], 1], 3),
        ([[[2, 1], [1, 1], [1, BIG], [1, 1]], 1], 3),
        ([[[1, 1], [1, 2], [1, 1], [1, 3], [1, 2]], 2], 4)]),
    'crossing': (crossing, [
        ([[7], 2], 0), ([[1,-1,8], 1], 0), ([[0,-1,0,-1,2], 1], -1),
        ([[1,BIG], 1], BIG-1), ([[2,3,7,10], 1], 1)]),
    'gradient': (gradient, [
        ([[], 1], 0), ([[[0,0],[1,1]], 2], 0),
        ([[[0,0],[1,BIG],[2,2*BIG+1]], 1], 2),
        ([[[0,10],[2,6],[3,4]], 1], 2), ([[[1,9],[2,8],[3,7]], 1], 1)]),
    'quarry': (quarry, [
        ([[[1]]], 1), ([[[0]]], 0), ([[[-1]]], 0), ([[[0,1],[1,0]]], 2),
        ([[[1,0],[-1,1]]], 0), ([[[1]+[0]*9]+[[0]*10 for _ in range(9)]], 48620)]),
    'radio': (radio, [
        ([2, []], 0), ([2, [[1,1,2],[1,2,1],[2,1,2],[3,2,1]]], 1),
        ([3, [[1,1,2],[1,2,3],[3,1,3],[2,3,2],[3,2,3]]], 3),
        ([2, [[2,1,2],[1,1,2],[3,1,2]]], 1)]),
    'bubbles': (bubbles, [
        ([[], 2], 0), ([[0,0,1,1,0,0], 2], 1), ([[0,1,2,2,1,0], 2], 3),
        ([[1]*50, 5], 1), ([[1,2,1], 2], 0)]),
    'rotor': (rotor, [
        ([[], 2, 3], 0), ([[1,1,0], 8, 4], 6), ([[9,0,9], 10, BIG], 11),
        ([[0,0,0], 3, 1], 0), ([[1,0,1], 2, 20], 3)]),
    'switchback': (switchback, [
        ([[], 2], 0), ([[5,5,5], 1], 1), ([[0,BIG,-BIG,0], BIG], 4),
        ([[1,2,3,4,2], 2], 3), ([[2,4,2,4,2], 2], 5)]),
    'locker': (locker, [
        ([[], 2], 0), ([[[1,1],[2,1],[2,-1]], 2], 1), ([[[1,0],[2,0],[1,-1]], 1], 0),
        ([[[BIG,1],[BIG,0],[BIG,-1]], 2], 2), ([[[1,-1]], 3], 0)]),
    'posters': (posters, [
        ([[]], 0), ([[[-10**12,-10**12,10**12,10**12]]], 4*10**24),
        ([[[0,0,1,1]]*2], 0), ([[[0,0,1,1]]*3], 1), ([[[0,0,3,3],[2,2,4,4]]], 11)]),
    'studio': (studio, [
        ([[], 5, 1], 0), ([[1,9,1], 2, 0], 2), ([[1,9,1], 2, 1], 1),
        ([[1,2,3], 6, BIG], 3), ([[BIG,1,BIG], 0, 0], 0)]),
}


PUBLIC = {
    'gallery': [
        [[[4,6,1,9],[0,2,1,8],[2,4,2,1]],3], [[[2,5,2,7],[1,3,3,9],[5,8,2,8]],2],
        [[[1,3,1,7],[4,5,1,8]],2], [[[0,1,1,8],[1,2,2,9],[2,4,1,6]],1],
        [[[1,3,2,-4],[0,1,1,-2]],2]],
    'shelf': [
        [[[1,4],[2,4],[1,6],[1,6],[3,4],[1,6]],1], [[[1,3],[2,3],[1,2],[3,3],[1,4],[1,2]],2],
        [[[1,9],[1,8],[1,9],[1,7],[1,8]],2], [[[1,5],[2,5],[2,5],[3,5],[1,6],[1,5]],1],
        [[[2,4],[1,4],[1,7],[1,4]],1]],
    'crossing': [
        [[5,4,20,1],2], [[2,-1,-1,8,9],2], [[3,-1,4,-1,9],1],
        [[1,10,11,17,20],1], [[4,10,8],3]],
    'gradient': [
        [[[1,5],[3,3],[4,2]],1], [[[1,7],[3,11],[4,15],[7,19]],3],
        [[[1,2],[2,1],[4,0]],1], [[[0,0],[2,2**56],[4,2**57+1]],2],
        [[[2,8],[5,12]],4]],
    'quarry': [
        [[[0,0,0],[0,1,0],[0,0,0]]], [[[1,0,0],[0,1,0]]], [[[0,-1],[0,1]]],
        [[[1,0,0,1]]], [[[-1,1],[0,0]]]],
    'radio': [
        [3,[[3,1,2],[1,1,2],[3,1,3]]], [4,[[1,2,3],[1,1,2],[1,3,1],[3,3,4]]],
        [3,[[1,2,1],[1,1,2],[2,2,1],[3,1,3]]], [4,[[1,1,2],[1,2,3],[3,2,1],[2,1,2],[3,1,3]]],
        [2,[[2,1,2],[1,2,1],[3,1,2],[3,2,1]]]],
    'bubbles': [
        [[1,2,2,1],2], [[2,2,2,1,1,1,2,2,2],3], [[2,2,1,1,1,2],3],
        [[1,3,0,0,3,1,2],2], [[0,1,0,1],2]],
    'rotor': [
        [[1,0],10,30], [[1,1,0],9,3], [[9,1,2,7],10,4],
        [[1,1,2,0],3,1], [[3,1,3,2],8,0]],
    'switchback': [
        [[4,6,7,3,9],3], [[9,6,8,6,2],2], [[1,2,3,4],2],
        [[3,3,4,2],3], [[0,-2,0,2,0],2]],
    'locker': [
        [[[1,2],[2,2],[3,2]],3], [[[1,1],[1,2]],3], [[[2,0],[7,0],[8,0],[7,-1]],2],
        [[[9,1],[9,-1],[3,-1]],3], [[[4,0],[5,0],[4,-1],[6,1]],2]],
    'posters': [
        [[[-2,-2,2,2],[0,-2,3,2]]], [[[1,1,3,3],[3,1,5,3]]], [[[0,0,5,5],[1,1,4,4],[2,2,3,3]]],
        [[[0,0,2,2],[0,0,2,2],[1,1,2,3]]], [[[-10**9,-1,10**9,1]]]],
    'studio': [
        [[2,30,2,1],6,1], [[3,9,9,3],6,0], [[8,1,1,2],4,3],
        [[2,2,8,2,2],8,1], [[5,5,1],4,0]],
}


def sample(key, rng):
    pick, rand = rng.choice, rng.randint
    if key == 'gallery':
        shows = []
        for _ in range(rand(5, 16)):
            start = rand(0, 16)
            shows.append([start, start + rand(1, 5), rand(1, 4), rand(-6, 20)])
        return [shows, rand(1, 6)]
    if key == 'shelf':
        seats = rand(1, 8)
        ids = seats + rand(1, 4)
        return [[[pick([1, 1, 1, 2, 3]), rand(1, ids)] for _ in range(rand(14, 40))], seats]
    if key == 'crossing':
        heights = [rand(0, 40) for _ in range(rand(3, 36))]
        for i in range(1, len(heights)-1):
            if rand(1, 5) == 1:
                heights[i] = -1
        return [heights, rand(1, 5)]
    if key == 'gradient':
        points = []
        x, slope = rand(-20, 0), pick([0, 0, -BIG, BIG])
        for _ in range(rand(3, 30)):
            x += rand(1, 5)
            points.append([x, x*slope + rand(-24, 24)])
        return [points, rand(1, 14)]
    if key == 'quarry':
        width = rand(2, 10)
        values = [0]*8 + [1, 1, -1]
        return [[[pick(values) for _ in range(width)] for _ in range(rand(2, 10))]]
    if key == 'radio':
        n = rand(2, 15)
        pairs = list(combinations(range(1, n+1), 2))
        log, added = [], []
        for _ in range(rand(12, 50)):
            op = pick([1, 1, 2, 3])
            a, b = pick(added if added and op == 2 and rand(0, 3) else pairs)
            if op == 1:
                added.append((a, b))
            log.append([op, a, b] if rand(0, 1) else [op, b, a])
        return [n, log]
    if key == 'bubbles':
        threshold = rand(2, 5)
        colors = [rand(0, 5) for _ in range(rand(2, 12))]
        if rand(0, 1):
            colors = colors + colors[::-1]
        line = [c for c in colors for _ in range(rand(1, threshold))]
        return [line[:50], threshold]
    if key == 'rotor':
        size = rand(2, 24)
        targets = []
        for _ in range(rand(3, 30)):
            targets.append(targets[-1] if targets and rand(1, 5) == 1 else rand(0, size-1))
        return [targets, size, rand(0, size)]
    if key == 'switchback':
        return [[rand(-10, 10) for _ in range(rand(5, 60))], rand(1, 17)]
    if key == 'locker':
        size = rand(1, 15)
        log = [[rand(1, size+3), -1 if rand(1, 4) == 1 else rand(0, size-1)]
               for _ in range(rand(10, 50))]
        return [log, size]
    if key == 'posters':
        scale = pick([1, 1, 10**11])
        rects = []
        for _ in range(rand(2, 15)):
            l, r = sorted(rng.sample(range(-10, 11), 2))
            b, t = sorted(rng.sample(range(-10, 11), 2))
            rects.append([l*scale, b*scale, r*scale, t*scale])
        return [rects]
    if key == 'studio':
        lengths = [rand(1, 25) for _ in range(rand(4, 30))]
        return [lengths, rand(1, sum(lengths)), rand(0, 18)]
    raise KeyError(key)


def cases(key):
    oracle, anchors = BANK[key]
    rng = Random('plan46-' + key)
    rows = [[args, want] for args, want in anchors]
    while len(rows) < 84:
        args = sample(key, rng)
        if args not in PUBLIC[key] and all(args != prev for prev, _ in rows):
            rows.append([args, oracle(*args)])
    return rows


def examples(key):
    oracle, _ = BANK[key]
    return [[args, oracle(*args)] for args in PUBLIC[key]]
