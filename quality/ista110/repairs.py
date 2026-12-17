"""Round 110 synthetic repairs. Only export rendered prompts to the device."""
from dataclasses import dataclass
from itertools import combinations, combinations_with_replacement, product, zip_longest

from quality.repair62.cases import Case, case


@dataclass(frozen=True)
class Repair(Case):
    broken: str

    @property
    def prompt(self):
        stub = self.signature + '\n    pass'
        original = super().prompt
        if original.count(stub) != 1:
            raise ValueError('Changed helper template')
        return original.replace(stub, self.broken)


def vectors(alphabet, size):
    for n in range(size + 1):
        for row in product(alphabet, repeat=n):
            yield list(row)


def repair(spec, contract, body, example, inputs, oracle, *, reverse=False):
    """Split records by the Round 62 digest, keeping the caller's input disjoint."""
    name, _, *rest = spec.split()
    tail = ''.join(', ' + arg for arg in rest)
    if reverse:
        caller = (f'def run(newest_first{tail}):\n'
                  f'    return [len(newest_first), {name}(newest_first[::-1]{tail})]')
    else:
        caller = (f'def run(head, tail{tail}):\n'
                  f'    return [{name}(head + tail{tail}), len(head) + len(tail)]')

    def pair(args, expected):
        rows, *options = args
        mid = len(rows) // 2
        if reverse:
            integration = ([rows[::-1], *options], [len(rows), expected])
        else:
            integration = ([rows[:mid], rows[mid:], *options], [expected, len(rows)])
        return (list(args), expected), integration

    item = case(name, spec, contract, caller, pair(*example)[1],
                (pair(args, oracle(*args)) for args in inputs))
    return Repair(**vars(item), broken=item.signature + '\n' + body)


def frames(data):
    if not data or data[0] >= len(data):
        return []
    end = 1 + data[0]
    return [data[1:end]] + frames(data[end:])


def fan_starts(values):
    decisive = [x >= 8 for x in values if x <= 3 or x >= 8]
    return sum(on and not prev for prev, on in zip([False] + decisive, decisive))


def column_names(labels):
    result = []
    for label in labels:
        candidates = [label] + [label + str(n) for n in range(2, len(result) + 2)]
        result.append(next(key for key in candidates if key not in result))
    return result


def admitted(times, width):
    return [t for i, t in enumerate(times)
            if sum(t // width == u // width for u in times[:i]) < 2]


DEV = [
    repair('read_frames data',
           'Each frame begins with a nonnegative integer length followed by exactly that many '
           'integer payload items. Return a list of payload lists in order, keeping empty frames. '
           'Discard an incomplete final frame.',
           """    out = []
    i = 0
    while i < len(data) and data[i]:
        n = data[i]
        out.append(data[i+1:i+1+n])
        i += n + 1
    return out""",
           (([1, 9, 0, 2, 8],), [[9], []]),
           product(vectors([0, 1, 2, 4], 4)), frames),

    repair('solo_ticks spans end',
           'Each [start, stop] covers the integer ticks from start inclusive to stop exclusive. '
           'Count ticks from 0 inclusive to end exclusive covered by exactly one span. '
           'Spans may repeat, overlap or extend outside the window. end is nonnegative.',
           """    busy = set()
    for a, b in spans:
        busy.update(range(max(a, 0), min(b, end)))
    return len(busy)""",
           (([[-2, 2], [1, 4]], 3), 2),
           product(vectors([[-2, 1], [0, 2], [1, 2], [1, 4], [2, 2]], 3), [0, 1, 3]),
           lambda spans, end: sum(sum(a <= i < b for a, b in spans) == 1 for i in range(end))),

    repair('fan_cycles readings',
           'A cooling fan starts off. Each integer reading of at least 8 switches it on, '
           'each reading of at most 3 switches it off. Other readings leave it unchanged. '
           'Return the number of off-to-on transitions in time order.',
           """    active = False
    starts = 0
    for temp in readings:
        if not active and temp > 8:
            starts += 1
        active = temp > 8
    return starts""",
           (([8, 4, 9, 3, 8],), 2),
           product(vectors([2, 3, 5, 8, 9], 4)), fan_starts, reverse=True),

    repair('line_parts text',
           r'Split string text into a list of lines. Each CRLF (\r\n) is one separator. '
           'A bare CR or LF is also one separator. Keep empty lines between separators '
           'and at the start. A final separator creates no extra line. Empty text gives []. '
           'The runtime lacks replace and splitlines.',
           r"""    if not text:
        return []
    return text.strip().split('\n')""",
           ((' red\r\n\rblue\n',), [' red', '', 'blue']),
           product(''.join(row) for row in vectors(['a', ' ', '\r', '\n'], 4)),
           lambda text: text.splitlines()),

    repair('admit_times times width',
           'Times are signed integer seconds in arrival order, possibly out of order by timestamp. '
           'For every integer k, the bucket from k*width inclusive to (k+1)*width exclusive '
           'accepts its first two arrivals, counting duplicates. Return accepted timestamps '
           'in original arrival order. width is a positive integer.',
           """    result = []
    for t in times:
        bucket = int(t / width)
        if not result or int(result[-1] / width) != bucket:
            result.append(t)
    return result""",
           (([-1, 0, -2, -1, 0], 2), [-1, 0, -2, 0]),
           product(vectors([-2, -1, 0, 2], 4), [2, 3]), admitted, reverse=True),

    repair('column_tags labels',
           'Return unique column names in input order. Keep each nonempty string label if unused. '
           'On collision append the smallest decimal integer starting at 2 that makes this '
           'label unused among names already returned. Existing digits are part of the label. '
           'Match case exactly.',
           """    counts = {}
    names = []
    for label in labels:
        counts[label] = counts.get(label, 0) + 1
        n = counts[label]
        names.append(label if n == 1 else label + str(n))
    return names""",
           ((['id', 'id2', 'id', 'id2'],), ['id', 'id2', 'id3', 'id22']),
           product(vectors(['x', 'X', 'x2', 'x3'], 4)), column_names),
]


def page_groups(pages, limit):
    cuts = [i for i in range(1, len(pages)) if pages[i] != pages[i-1] + 1]
    return [[pages[i], pages[min(i + limit, stop) - 1]]
            for start, stop in zip([0] + cuts, cuts + [len(pages)])
            for i in range(start, stop, limit)]


def interpolate(samples):
    return [(left + right) // 2 if x is None and None not in (left, right) else x
            for left, x, right in zip([None] + samples, samples, samples[1:] + [None])]


def packed(bits):
    binary = ''.join(map(str, bits)) + '0' * (-len(bits) % 8)
    return [int(binary[i:i+8], 2) for i in range(0, len(binary), 8)]


def perimeter(rows):
    cells = [(i, j) for i, row in enumerate(rows) for j, ch in enumerate(row) if ch == '#']
    shared = sum(abs(a-c) + abs(b-d) == 1 for (a, b), (c, d) in combinations(cells, 2))
    return 4 * len(cells) - 2 * shared


def final_lock(events):
    stack = []
    for event in events:
        if event > 0 and (not stack or stack[-1] == event):
            stack.append(event)
        elif stack and event == -stack[-1]:
            stack.pop()
    return [stack[-1] if stack else 0, len(stack)]


def fields(lines):
    result = []
    for line in lines:
        key, sep, value = line.partition('=')
        key = key.strip()
        if sep and key and key[0] != '#':
            result.append([key, value.strip()])
    return result


def waiting(arrivals, duration):
    # Any earlier arrival can start the chain delaying the current customer.
    return [max(t + (i-j)*duration for j, t in enumerate(arrivals[:i+1])) - arrival
            for i, arrival in enumerate(arrivals)]


HOLDOUT = [
    repair('page_chunks pages limit',
           'Pages are strictly increasing positive integers. Return a list of inclusive '
           '[first, last] print ranges in order. Take the longest consecutive group starting '
           'at each next page, up to limit pages. Never bridge a gap. limit is a positive integer.',
           """    out = []
    for i in range(0, len(pages), limit):
        part = pages[i:i+limit]
        out.append([part[0], part[-1]])
    return out""",
           (([1, 3, 4, 5], 2), [[1, 1], [3, 4], [5, 5]]),
           product((list(p) for n in range(8) for p in combinations(range(1, 8), n)), [1, 2, 3]),
           page_groups),

    repair('fill_samples samples',
           'Return a new list of signed integer samples, replacing each missing value (None) '
           'only if both immediate neighbours in the original list are integers. Fill with their '
           'average rounded down toward negative infinity. Keep all other entries as supplied.',
           """    result = samples[:]
    for i in range(1, len(samples)-1):
        if not samples[i] and samples[i-1] and samples[i+1]:
            result[i] = int((samples[i-1] + samples[i+1]) / 2)
    return result""",
           (([0, None, -3, 0, 4],), [0, -2, -3, 0, 4]),
           product(vectors([None, -3, 0, 2], 4)), interpolate, reverse=True),

    repair('icon_bytes bits',
           'Pack a list of integer bits into a list of byte values. Each group of eight bits '
           'starts with the most significant bit. Pad only a partial final byte on the right '
           'with zeros. Keep all-zero bytes. Empty input gives [].',
           """    result = []
    for i in range(0, len(bits)-7, 8):
        result.append(sum(b << k for k, b in enumerate(bits[i:i+8])))
    return result""",
           (([1, 0, 0, 0, 0, 0, 1, 0, 1],), [130, 128]),
           product(list(vectors([0, 1], 8)) +
                   [list(seed) * n for seed in ((0,), (1,), (0, 1), (1, 1, 0)) for n in range(9, 18)]),
           packed),

    repair('pixel_border rows',
           "Each string row of an image uses '#' for ink and '.' for blank. Rows start at the "
           'same left edge but may have different lengths. Return the total number of ink cell '
           'sides touching blank or missing cells, including the outer border and holes.',
           """    total = 0
    for row in rows:
        total += 4 * row.count('#')
        total -= 2 * row.count('##')
    return total""",
           ((['##', '#'],), 8),
           product(vectors(['', '.', '#', '##', '#.', '.#', '###', '#.#'], 3)), perimeter),

    repair('lock_depth events',
           'Start with a free lock. A positive integer acquires it for that ID if free or '
           'increments the depth if already owned by that ID. The matching negative integer '
           'releases one level. Ignore all other events. Return [owner, depth] or [0, 0] if free.',
           """    owner = 0
    depth = 0
    for e in events:
        if e > 0:
            owner = e
            depth += 1
        elif -e == owner:
            owner = depth = 0
    return [owner, depth]""",
           (([2, 2, 3, -2],), [2, 1]),
           product(vectors([-2, -1, 1, 2], 5)), final_lock, reverse=True),

    repair('field_rows lines',
           "Return [key, value] lists for the string lines in order, preserving duplicate keys. "
           "Split at the first '=' and strip whitespace around each side. Ignore lines lacking "
           "'=', empty keys and lines starting with '#' after trimming. Keep empty values. The runtime lacks partition.",
           """    rows = []
    for line in lines:
        parts = line.split('=')
        if len(parts) == 2 and parts[1]:
            rows.append(parts)
    return rows""",
           (([' # x=2', ' x =a=b ', 'x='],), [['x', 'a=b'], ['x', '']]),
           product(vectors(['a=1', 'a=', ' #a=b', ' =3', ' z = =x ', 'x', 'b= #9 '], 3)), fields),

    repair('dispatch_wait arrivals duration',
           'A single server takes jobs in list order. Arrivals are nondecreasing nonnegative '
           'integer times. The server starts free and works for duration time units per job, '
           'then immediately becomes free. Return a list of waiting times before service begins. '
           'duration is a positive integer.',
           """    waits = []
    free = 0
    for t in arrivals:
        waits.append(max(0, free - t))
        free = t + duration
    return waits""",
           (([0, 0, 1, 8], 3), [0, 3, 5, 1]),
           product((list(a) for n in range(6) for a in combinations_with_replacement([0, 1, 3, 6], n)),
                   [1, 2, 3]), waiting, reverse=True),

    repair('trace_columns lines',
           'Read a list of strings by columns from left to right. Return one string per column '
           'in a list, joining characters top to bottom. For a line missing that column insert '
           "a dot. Stop at the longest line. Return [] when there are no characters.",
           """    return [''.join(col) for col in zip(*lines)]""",
           ((['ax', '', 'b'],), ['a.b', 'x..']),
           product(vectors(['', 'a', 'bc', ' 1', 'xyz', '.'], 3)),
           lambda lines: [''.join(col) for col in zip_longest(*lines, fillvalue='.')]),
]
