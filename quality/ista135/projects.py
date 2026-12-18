"""Frozen two-function repairs. Export only tasks() to the isolated experiment."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from itertools import accumulate, groupby, product
import json

from quality.ista110.repairs import vectors


@dataclass(frozen=True)
class Module:
    fn: object
    parameters: str
    contract: str
    broken: str

    @property
    def name(self):
        return self.fn.__name__

    @property
    def signature(self):
        return f'{self.name}({self.parameters})'

    @property
    def source(self):
        return f'def {self.signature}:\n    return {self.broken}\n'


def live_seats(events):
    last = {abs(v): v for v in events if v}
    return sorted(v for v in last.values() if v > 0)


def first_block(seats, width):
    # A candidate start is forbidden if its range would contain any seat.
    occupied = {s - delta for s in seats for delta in range(width)}
    return min(set(range(1, max(seats, default=0) + 2)) - occupied)


def clean_signal(readings):
    return [v for v, group in groupby(readings) if len(list(group)) >= 2]


def strongest_peak(levels):
    candidates = [(min(y-x, y-z), -i)
                  for i, (x, y, z) in enumerate(zip(levels, levels[1:], levels[2:]), 1)
                  if x < y > z]
    return -max(candidates)[1] if candidates else -1


def cart_prices(lines):
    counts = Counter()
    for price, delta in lines:
        counts[price] += delta
    return sorted(counts.elements())


def bundle_due(prices, size):
    # Sum the biggest size-1 entries of each complete descending group.
    order = sorted(prices, reverse=True)
    return sum(sum(order[i:i+size-1]) for i in range(0, len(order), size))


def occupied_hours(windows):
    return [h for h in range(24) if any((h-a) % 24 < (b-a) % 24 for a, b in windows)]


def longest_idle(hours):
    if not hours:
        return 24
    return max(b-a-1 for a, b in zip(hours, hours[1:] + [hours[0]+24]))


def read_fields(raw):
    fields = ['']
    chars = iter(raw)
    for ch in chars:
        if ch == '|':
            fields.append('')
        else:
            fields[-1] += next(chars, '!') if ch == '!' else ch
    return fields


def common_field(parts):
    tally = Counter(p for p in parts if p)
    return tally.most_common(1)[0][0] if tally else ''


def unit_moves(commands):
    return [move for segment in commands for move in
            ([1] if segment[0] == 'R' else [-1]) * int(segment[1:])]


def loop_step(moves, size):
    positions = [x % size for x in accumulate(moves, initial=0)]
    return next((i for i, x in enumerate(positions) if x in positions[:i]), -1)


def digest(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def make(name, first, second, example, inputs, intermediate, options=((),)):
    arg = first.parameters
    suffix = second.parameters[len(second.parameters.split(',')[0]):]
    params = arg + suffix
    expression = f'{second.name}({first.name}({arg}){suffix})'
    caller = (f'from first import {first.name}\nfrom second import {second.name}\n\n'
              f'def process({params}):\n    return {expression}\n')

    def check(raw, *extra):
        return ([raw, *extra], second.fn(first.fn(raw), *extra))

    visible = check(*example)
    prompt = (f'Both modules need repairs. Keep caller.py unchanged. '
              'Preserve signatures and inputs. Use one plain Python function per edited file, '
              'no imports. All numbers are integers.\n'
              f'{first.signature} — {first.contract}\n'
              f'{second.signature} — {second.contract}\n'
              f'Checked example: process({", ".join(map(repr, example))}) returns {visible[1]!r}.')
    job = dict(name=name, prompt=prompt,
               files={'first.py': first.source, 'second.py': second.source, 'caller.py': caller})

    # Disjoint first-module and pipeline inputs. Exercise the second module
    # separately on its own domain, even where intermediate values coincide.
    single, joined = [], []
    for raw in inputs:
        if raw == example[0]:
            continue
        if int(digest(raw), 16) % 3:
            single.append(([raw], first.fn(raw)))
        else:
            joined.extend(check(raw, *extra) for extra in options)
    other = [([row, *extra], second.fn(row, *extra))
             for row in intermediate for extra in options]
    return job, (first, second), (params, expression), (single, other, [visible] + joined)


def signals():
    # Include isolated readings between two runs as well as initial and trailing noise.
    for row in vectors([-2, 1, 4], 5):
        stable = [x for x in row for _ in range(2)]
        yield stable
        for i in sorted({0, len(row), len(stable)}):
            yield stable[:i] + [0] + stable[i:]


def projects():
    yield make('seat_queue',
        Module(live_seats, 'events',
               'Start empty. Positive s reserves seat s and negative -s releases seat s. '
               'Process in order. Ignore zero. Return sorted distinct reserved seat IDs.',
               'sorted(s for s in events if s > 0)'),
        Module(first_block, 'seats, width',
               'Given sorted distinct reserved positive seats, find the smallest positive start '
               'of width consecutive free seats. Width is positive and seats are unbounded.',
               'max(seats + [0]) + 1'),
        ([1, 2, 4, -2, 4], 2),
        vectors([-2, -1, 0, 1, 2, 4], 4),
        ([i+1 for i in range(7) if mask & (1 << i)] for mask in range(128)),
        [(1,), (2,), (3,), (6,)])

    yield make('sensor_noise',
        Module(clean_signal, 'readings',
               'For each maximal run of equal readings, emit its value once if the run has '
               'at least two samples. Return a list in time order. Do not merge across discarded runs.',
               'list(readings)'),
        Module(strongest_peak, 'levels',
               'Return the zero-based index of a strict interior peak higher than both immediate neighbours. '
               'Maximise its smaller drop to those neighbours, then prefer the earliest. Return -1 if none.',
               'levels.index(max(levels)) if levels else -1'),
        ([2, 2, 0, 4, 4, 4, 1, 1],),
        signals(),
        vectors([-3, 0, 1, 6], 5))

    yield make('bundle_sales',
        Module(cart_prices, 'lines',
               'Each line is [positive price, signed quantity change]. Sum changes by price. '
               'Return a sorted ascending list with each price repeated its final quantity, '
               'omitting nonpositive totals.',
               'sorted(p for p, delta in lines for i in range(delta))'),
        Module(bundle_due, 'prices, size',
               'Group the individual prices from highest to lowest in blocks of size (at least 2). '
               'The cheapest item in each complete block is free. Charge all remaining items. Return the total.',
               'sum(prices)'),
        ([[2, 2], [8, 3], [8, -1]], 3),
        vectors([[2, -2], [2, 1], [5, -1], [5, 2], [9, 3]], 4),
        vectors([2, 3, 9], 5), [(2,), (3,), (5,)])

    yield make('clock_batch',
        Module(occupied_hours, 'windows',
               'Each [start, end] marks busy hours on a 24-hour clock, start included and end excluded '
               '(both 0..23). Wrap past midnight if end < start. Equal endpoints mark nothing. '
               'Return sorted distinct busy hours.',
               'sorted(h for a, b in windows for h in range(a, b))'),
        Module(longest_idle, 'hours',
               'Given sorted distinct busy hours, return the longest consecutive stretch of free hours, '
               'including across midnight. Return 24 if all hours are free.',
               '24 - len(hours)'),
        ([[22, 2], [11, 14]],),
        vectors([[0, 0], [23, 1], [2, 5], [3, 9], [9, 2], [1, 23]], 4),
        [list(range(24))] + [[x for i, x in enumerate((0, 1, 4, 9, 12, 15, 18, 22, 23))
                             if mask & (1 << i)] for mask in range(512)])

    yield make('wire_fields',
        Module(read_fields, 'raw',
               'Split the string on |, retaining empty fields including trailing ones. '
               '! quotes the next character literally, removing the !. Keep a final unpaired ! literally. '
               'Return a list of strings.',
               "raw.split('|')"),
        Module(common_field, 'parts',
               'Return the most frequent nonempty string, case sensitive. Break ties by first appearance '
               'in the input. Return the empty string if there are no nonempty strings.',
               "max(parts) if parts else ''"),
        ('x!|y|z|x!|y',),
        (''.join(v) for v in vectors('xX!|', 5)), vectors(['', 'x', 'X', '!|'], 5))

    yield make('robot_path',
        Module(unit_moves, 'commands',
               'Each command is R or L followed by a nonnegative decimal count. '
               'Expand commands in order into a list of individual steps, +1 for R and -1 for L.',
               "[1 if s[0] == 'R' else -1 for s in commands]"),
        Module(loop_step, 'moves, size',
               'Start at 0 on a ring of positive size. Apply each unit step modulo size. '
               'Return the number of steps taken when first reaching any previously visited position, '
               'including the start. Return -1 if there is no repeat.',
               'len(moves) if sum(moves) % size == 0 else -1'),
        (['L0', 'R12', 'L1'], 5),
        vectors(['R0', 'L1', 'R2', 'L3', 'R10'], 4),
        vectors([-1, 1], 6), [(1,), (2,), (5,), (11,)])
