"""Frozen authored repairs. Only jobs() may be sent to either model.

Each oracle yields a helper check and the corresponding check through a
different interface. Hold out every fourth input exclusively for the caller.
The separate visible example is excluded from both banks.
"""
import ast
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from itertools import combinations, product


@dataclass(frozen=True)
class Case:
    id: str
    name: str
    args: list
    contract: str
    caller: str
    example: tuple
    checks: list
    caller_checks: list

    @property
    def signature(self):
        return f"def {self.name}({', '.join(self.args)}):"

    def wrap(self, src):
        """Build a single source for the sandbox. Never evaluate it here."""
        caller = ast.parse(self.caller)
        helper, = ast.parse(src).body
        if not isinstance(helper, ast.FunctionDef) or helper.name != self.name:
            raise ValueError('Expected the single requested function')
        caller.body[0].body.insert(0, helper)
        return ast.unparse(caller)

    @property
    def prompt(self):
        inputs, expected = self.example
        call = ', '.join(map(repr, inputs))
        return (
            f"Repair helper.py for the supplied Python project. {self.contract}\n\n"
            f"# client.py\nfrom helper import {self.name}\n{self.caller}\n\n"
            f"# helper.py\n{self.signature}\n    pass\n\n"
            f"Checked example: run({call}) == {expected!r}\n"
            "Return only one Python fenced code block with the complete helper function. "
            "Keep the exact signature. No caller, imports, annotations, tests or explanation. "
            "Do not mutate any input. Use basic Python builtins and list, string, set or dict "
            "operations only. All sequences supplied as inputs are lists unless specified as strings."
        )


def jobs():
    return [dict(id=c.id, prompt=c.prompt) for c in CASES]


def case(key, signature, contract, caller, example, pairs):
    name, *args = signature.split()
    checks, callers = [], []
    # Sort by input digest first to avoid systematically selecting one suffix.
    unique = {}
    for unit, integration in pairs:
        key_bytes = json.dumps(unit[0]).encode()
        if unique.setdefault(key_bytes, (unit, integration)) != (unit, integration):
            raise ValueError('Inconsistent check for the same input')
    ordered = sorted(unique, key=lambda data: hashlib.sha256(data).digest())
    for i, data in enumerate(ordered):
        unit, integration = unique[data]
        if integration[0] != example[0]:
            if i % 4 == 0:
                callers.append(integration)
            else:
                checks.append(unit)
    return Case(key, name, args, contract, caller, example, checks, callers)


def badges():
    for floor, used in product((-3, 0, 2, 7), ([], [2], [0, 2, 1], [7, 8, 7], [-2, -3],
                                                [0, 0, 3, 1, 2], [2, 4, 4], [-1, 7, 0])):
        want = min(set(range(floor, floor + len(used) + 1)) - set(used))
        yield ([used, floor], want), ([used[:1], used[1:], floor-1], 'B' + str(want))


def notes():
    # Work from known literal runs, comparing with an independent run scanner.
    for a, b, c in product(range(5), range(4), range(3)):
        text = '~'*a + 'p' + '~'*b + 'q' + '~'*c
        parts = ['~'*(k//2) + (' ' if k % 2 else '') for k in (a, b, c)]
        result = parts[0] + 'p' + parts[1] + 'q' + parts[2]
        yield ([text], result), ([text[:2], text[2:]], '[' + result + ']')
    for text, want in [('', ''), ('  ', '  '), ('~~~', '~ '), ('x y', 'x y')]:
        yield ([text], want), ([text[:1], text[1:]], '[' + want + ']')


def edits():
    for n in range(5):
        for events in product(('a', 'b', '-a', '-b'), repeat=n):
            live = [e for i, e in enumerate(events)
                    if len(e) == 1 and e not in events[i+1:] and '-'+e not in events[i+1:]]
            yield ([list(events)], live), ([list(reversed(events))], ','.join(live))


def mosaic():
    for h, w in product(range(1, 7), range(1, 7)):
        flat = [(7*k + 3) % 11 - 4 for k in range(w*h)]
        board = [flat[k:k+w] for k in range(0, len(flat), w)]
        cells = sorted(product(range(h), range(w)),
                       key=lambda rc: (sum(rc), -rc[0] if sum(rc) % 2 else rc[0]))
        walk = [board[r][c] for r, c in cells]
        yield ([board], walk), ([flat, w], walk[::-1])


def gears():
    for n in range(1, 5):
        for colors in product('ab', repeat=n):
            ring = ''.join(colors)
            for mask in sorted({'?'*n, 'a'*n, 'b'*n, ring[::-1], 'a'+'?'*(n-1), '?'*(n-1)+'b'}):
                valid = [k for k in range(n) if all(
                    ch == '?' or ch == ring[(i+k) % n] for i, ch in enumerate(mask))]
                k = min(valid, default=-1)
                yield ([ring, mask], k), ([mask, ring], 0 if k < 0 else k+1)


def syllables():
    for words, n in product((['a', 'bb'], ['a', 'ab', 'ba'], ['ab', 'a', 'aba', 'bc'],
                             ['a', 'aaa', 'aaaa'], [], ['a', 'a', 'b']), range(6)):
        for chars in product('ab', repeat=n):
            text = ''.join(chars)
            lengths = []
            for bits in product((0, 1), repeat=max(n-1, 0)):
                cuts = [0] + [i for i, bit in enumerate(bits, 1) if bit] + [n]
                if all(text[i:j] in words for i, j in zip(cuts, cuts[1:])):
                    lengths.append(len(cuts)-1)
            best = min(lengths, default=-1) if text else 0
            yield ([text, words], best), ([text.upper(), words], None if best == -1 else best*5)


def seats():
    for weights, count in product(([1], [1, 1], [0, 4, 0], [1, 1, 1], [1, 4, 5], [4, 1, 2],
                                   [4, 4, 1, 3], [10**18, 10**18 + 1]), range(10)):
        quotas = [Fraction(w*count, sum(weights)) for w in weights]
        out = [int(q) for q in quotas]
        for _ in range(count-sum(out)):
            i = max(range(len(out)), key=lambda j: quotas[j] - out[j])
            out[i] += 1
        yield ([weights, count], out), ([count+1, weights[::-1]], out[::-1])


def lanterns():
    for n in range(6):
        for values in product((-2, 1, 3), repeat=n):
            best = 0
            for k in range(1, n+1):
                for take in combinations(range(n), k):
                    if n == 1 or all((i+1) % n not in take for i in take):
                        best = max(best, sum(values[i] for i in take))
            yield ([list(values)], best), ([[v+2 for v in values]], best+10)


def ferry():
    for n in (1, 2, 3, 4):
        for times in product((-1, 1, 2), repeat=n):
            for first in (0, 2):
                # Exhaust every sequence of hops rather than using a recurrence.
                fares = []
                for k in range(n):
                    for stops in combinations(range(1, n), k):
                        path = (0,) + stops + (n,)
                        if max(b-a for a, b in zip(path, path[1:])) <= 2:
                            cost = sum(times[i-1] for i in path[1:])
                            fares.append(cost + (first if path[1] == 2 else 0))
                fare = min(fares)
                yield ([list(times), first], fare), ([list(reversed(times)), first], [fare, fare < 0])


def history():
    for n in range(6):
        for commands in product('xy<>', repeat=n):
            # Snapshots describe the entire text after each surviving append.
            states, position = [''], 0
            for command in commands:
                if command == '<':
                    position = max(0, position-1)
                elif command == '>':
                    position = min(position+1, len(states)-1)
                else:
                    states = states[:position+1] + [states[position]+command]
                    position += 1
            current = states[position]
            yield ([''.join(commands)], current), ([list(commands)], current.upper())


def tiles():
    for n in range(6):
        for line in product((0, 1, 2), repeat=n):
            out = []
            previous_merged = False
            for x in filter(bool, line):
                if out and out[-1] == x and not previous_merged:
                    out[-1] *= 2
                    previous_merged = True
                else:
                    out.append(x)
                    previous_merged = False
            out.extend([0]*(n-len(out)))
            yield ([list(line)], out), ([list(reversed(line))], out[::-1])


def relay():
    for n in range(2, 6):
        for bits in product((0, 1), repeat=n+1):
            pairs = [[i, (i+1) % n] for i in range(n)] + [[0, n-1]]
            edges = [pair for pair, bit in zip(pairs, bits) if bit]
            for target in range(n):
                # Enumerate simple paths in these tiny directed graphs.
                paths = [[0]]
                for _ in range(n-1):
                    paths += [path+[b] for path in paths for a, b in edges
                              if path[-1] == a and b not in path]
                length = min((len(p)-1 for p in paths if p[-1] == target), default=-1)
                yield ([edges, target], length), ([target, [p[::-1] for p in edges]], length+1)
    for edges, goal, answer in [
        ([[0, 4], [2, 3], [0, 2], [4, 3], [0, 3]], 3, 1),
        ([[0, 11], [11, 0], [8, 9]], 9, -1),
        ([[21, 8], [0, 21], [21, 21]], 8, 2),
        ([[0, 8], [0, 7], [8, 5], [5, 4], [7, 4]], 4, 2),
    ]:
        yield ([edges, goal], answer), ([goal, [p[::-1] for p in edges]], answer+1)


CASES = (
    case('badges', 'vacancy used floor',
         'Return the smallest integer at least floor absent from used. The list of integers '
         'can be empty, unordered or contain duplicates and negatives.',
         """def run(old, active, last):
    return 'B' + str(vacancy(old + active, last + 1))""",
         ([[3, 9], [4, 3], 2], 'B5'), badges()),
    case('notes', 'decode text',
         'Decode the string text from left to right. Each pair of consecutive tildes '
         'produces one literal tilde, and each remaining unpaired tilde produces one '
         'space. Copy every other character exactly, including spaces.',
         """def run(left, right):
    return '[' + decode(left + right) + ']'""",
         (['~', '~~z'], '[~ z]'), notes()),
    case('edits', 'active events',
         'Process events oldest first. A lowercase letter adds a tag or moves an active '
         'tag to the end. A minus sign followed by a letter removes that tag if active. '
         'Return the final list of active letters, earliest surviving addition first.',
         """def run(newest_first):
    return ','.join(active(newest_first[::-1]))""",
         ([['a', '-c', 'b', 'a']], 'b,a'), edits()),
    case('mosaic', 'scan board',
         'Return the values in this nonempty rectangular integer matrix by increasing '
         'zero-based row plus column. For equal sums visit smaller rows first when the '
         'sum is even, larger rows first when odd. Return one flat list.',
         """def run(flat, width):
    board = [flat[i:i+width] for i in range(0, len(flat), width)]
    return scan(board)[::-1]""",
         ([[8, 9, 5, 6], 2], [6, 9, 5, 8]), mosaic()),
    case('gears', 'turn ring mask',
         'Return the minimum number of one-character left rotations of ring needed to '
         'match mask, or -1 if impossible. Both are strings of the same positive length. '
         'Ring contains lowercase letters. A ? in mask matches one arbitrary character, '
         'all other letters must match exactly. Zero turns are allowed.',
         """def run(pattern, wheel):
    return turn(wheel, pattern) + 1""",
         (['b?a', 'abc'], 2), gears()),
    case('syllables', 'fewest text words',
         'Return the minimum number of entries from words whose concatenation equals '
         'the string text, reusing entries freely. Entries are nonempty strings. '
         'Return 0 for empty text, -1 for an impossible match. The list may be empty.',
         """def run(title, dictionary):
    count = fewest(title.lower(), dictionary)
    return None if count == -1 else count * 5""",
         (['ABC', ['ab', 'a', 'bc']], 10), syllables()),
    case('seats', 'allocate weights count',
         'Split count identical seats proportionally among weights. Return the integer '
         'allocations as a list in input order. Each initially receives its exact quota '
         'rounded down. Assign the remaining seats one per recipient in descending order '
         'of fractional remainder, breaking ties by smaller index. The count and weights '
         'are nonnegative integers, the sum of weights is positive. Preserve exactness '
         'even with weights above 10**18.',
         """def run(total, back_to_front):
    return allocate(back_to_front[::-1], total-1)[::-1]""",
         ([4, [1, 1]], [1, 2]), seats()),
    case('lanterns', 'brightest values',
         'Return the largest sum from selecting nonadjacent positions in a circular list '
         'of integers. The first and last positions are adjacent if distinct. A singleton '
         'can be selected. Empty input and selecting nothing are allowed.',
         """def run(readings):
    return 10 + brightest([x - 2 for x in readings])""",
         ([[6, 2, 3, 7]], 15), lanterns()),
    case('ferry', 'cheapest tolls fee',
         'Start at dock 0 and reach dock len(tolls) by forward jumps of one or two. '
         'Pay tolls[i-1] whenever you land at dock i. Only if the very first jump spans '
         'two docks, pay fee once in addition. Return the minimum total fare. Tolls are '
         'a nonempty list of possibly negative integers. Fee is a nonnegative integer.',
         """def run(reversed_fares, express):
    fare = cheapest(reversed_fares[::-1], express)
    return [fare, fare < 0]""",
         ([[4, -3, 5], 1], [2, False]), ferry()),
    case('history', 'edit commands',
         'Return the final text after interpreting the string commands from left to right. '
         'Every lowercase letter appends itself and discards any redo history. A < undoes '
         'one append. A > redoes the most recently undone append. Ignore unavailable '
         'undo and redo operations. Start with empty text.',
         """def run(keys):
    return edit(''.join(keys)).upper()""",
         ([['p', 'q', '<', 'r', '>']], 'PR'), history()),
    case('tiles', 'slide line',
         'Slide a list of nonnegative integers left. Discard zeros, then scan left to '
         'right. Merge equal adjacent values into their sum, using each original value '
         'at most once. A merged tile cannot merge again on this slide. Pad with zeros '
         'on the right to the original length. Return the list. Empty input is valid.',
         """def run(row):
    return slide(row[::-1])[::-1]""",
         ([[4, 2, 0, 2]], [0, 0, 4, 4]), tiles()),
    case('relay', 'hops edges target',
         'Each pair [a, b] in edges allows a directed trip from a to b. Return the '
         'minimum number of trips from 0 to target, or -1 if unreachable. Vertices are '
         'nonnegative integers. The list may be empty, contain cycles or repeat edges.',
         """def run(destination, inbound):
    return 1 + hops([[a, b] for b, a in inbound], destination)""",
         ([3, [[2, 0], [3, 2]]], 3), relay()),
)
