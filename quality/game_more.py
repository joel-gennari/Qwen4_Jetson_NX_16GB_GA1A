"""Deterministic supplementary puzzle cases. No model or candidate dependencies."""
from itertools import combinations, product
from random import Random

if __package__:
    from .game import TASKS
else:
    from game import TASKS


def _crystals(grid):
    board = {complex(r, c): tile for r, row in enumerate(grid) for c, tile in enumerate(row)}
    start, = (p for p in board if board[p] == 'S')
    remaining = frozenset(p for p in board if board[p] == '*')
    layer = {(start, 0, remaining)}
    seen = set()
    distance = 0
    while layer:
        if any(board[p] == 'E' and not todo for p, bit, todo in layer):
            return distance
        seen.update(layer)
        layer = {(q, bit ^ (board[q] == '!'), todo - {q})
                 for p, bit, todo in layer
                 for q in (p - 1, p + 1, p - 1j, p + 1j)
                 if board.get(q, '#') not in ('#', str(1 - bit))} - seen
        distance += 1
    return -1


def _tick(height, width, positions, moves):
    # Enumerate every move/stay assignment. The largest feasible move set is
    # unique because any two compatible survivors can move together.
    board = {complex(r, c) for r in range(height) for c in range(width)}
    origin = [complex(*p) for p in positions]
    directions = dict(zip('UDLR.', (-1, 1, -1j, 1j, 0)))
    requested = [p + directions[m] for p, m in zip(origin, moves)]
    dest = [q if q in board else p for p, q in zip(origin, requested)]
    choices = [(p, q) if p != q and dest.count(q) == 1 else (p,)
               for p, q in zip(origin, dest)]
    feasible = []
    for out in product(*choices):
        if len(set(out)) != len(origin):
            continue
        if any(out[i] == origin[j] and out[j] == origin[i]
               for i, j in combinations(range(len(out)), 2)):
            continue
        feasible.append((sum(p != q for p, q in zip(origin, out)), out))
    most = max(n for n, out in feasible)
    result, = (out for n, out in feasible if n == most)
    return [[int(p.real), int(p.imag)] for p in result]


def _board(rng, i):
    # 24 per crystal count, 0 through 4. Alternate dense and sparse obstacles.
    h, w = rng.randint(2, 4), rng.randint(3, 5)
    chars = '.......!!01#' if i % 2 else '...!01##'
    tiles = list('SE' + '*' * (i % 5))
    tiles.extend(rng.choices(chars, k=h * w - len(tiles)))
    rng.shuffle(tiles)
    return ([''.join(tiles[r:r+w]) for r in range(0, len(tiles), w)],)


def _players(rng, i):
    h, w = rng.randint(3, 5), rng.randint(4, 6)
    r, c = rng.randrange(h - 1), rng.randrange(w - 2)
    kind = i % 6
    if kind in (0, 1):
        # 4- and 6-player rings in both directions.
        n = kind + 2
        pos = [(r, x) for x in range(c, c+n)] + [(r+1, x) for x in reversed(range(c, c+n))]
        moves = 'R'*(n-1) + 'D' + 'L'*(n-1) + 'U'
        if (i // 6) % 2:
            moves = 'D' + 'L'*(n-1) + 'U' + 'R'*(n-1)
    elif kind == 2:
        # A forbidden swap and a separate successful move.
        pos, moves = [(r,c), (r,c+1), (r+1,c)], 'RLR'
    elif kind == 3:
        # A cancellation ripple from the right edge or a stationary occupant.
        pos = [(r, x) for x in range(w)]
        moves = 'R'*(w-1) + rng.choice('R.')
    elif kind == 4:
        # A collision breaks a four-player cycle.
        pos = [(r,c), (r,c+1), (r+1,c+1), (r+1,c), (r+1,c+2)]
        moves = 'RDLUL'
    else:
        pos = rng.sample(list(product(range(h), range(w))), rng.randint(2, 8))
        moves = rng.choices('UDLR.', k=len(pos))
    shuffled = list(zip(pos, moves))
    rng.shuffle(shuffled)
    return h, w, [list(p) for p, m in shuffled], ''.join(m for p, m in shuffled)


def cases(name):
    specifications = {'crystal_steps': (_crystals, _board, 72101),
                      'resolve_tick': (_tick, _players, 72102)}
    for task, _, fixtures in TASKS:
        oracle = specifications[task][0]
        for args, expected in fixtures:
            assert oracle(*args) == expected, (task, args)
    oracle, make, seed = specifications[name]
    rng = Random(seed)
    seen = {repr(args) for task, _, fixtures in TASKS if task == name for args, _ in fixtures}
    result = []
    while len(result) < 120:
        args = make(rng, len(result))
        key = repr(args)
        if key in seen:
            continue
        seen.add(key)
        result.append((args, oracle(*args)))
    return result
