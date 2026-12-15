"""Independent oracles for the twelve static menus. Never evaluate response text."""
import ast
from collections import Counter
from hashlib import sha256
import inspect
from bisect import bisect_left, bisect_right
from decimal import Decimal, ROUND_HALF_UP
from itertools import product, permutations
import unittest

from quality.variants61.cases import CASES, EXAMPLES, grade


# Mirror the four candidate expressions per task in ordinary test code.
# Match their syntax against the displayed options to catch transcription errors.
def caption(end, w):
    return end // w + 1, (end - 1) // w, -(-end // w), end // w


def ballot(p, n):
    return (p, n), (p, -n), (-p, n), (-p, -n)


def thermal(field):
    return (field - 16 if field >= 16 else field, field - 32 if field > 16 else field,
            field - 32 if field >= 15 else field, (field ^ 16) - 16)


def ledger(scaled):
    return scaled // 100, (scaled + 49) // 100, (scaled + 50) // 100, (scaled - 50) // 100 + 1


def marquee(n, i, j):
    return (n - j, n - i + 1), (n - j - 1, n - i), (n - j - 1, n - i - 1), (n - j, n - i)


def occupancy(times, pivot):
    return (bisect_right(times, pivot), bisect_left(times, pivot - 1),
            bisect_right(times, pivot + 1), bisect_left(times, pivot))


def paint(found, value, default):
    return (value if found else default, value if value is not None else default,
            value or default, default if found else value)


def duty(size, tick):
    return (tick - 1) % size, (1 - tick) % size, (-tick) % size, (tick + 1) % size


def relays(a, b, c, d):
    return (a ^ b) | (c ^ d), (a | b) ^ (c | d), (a | c) & (b | d), (a | c) ^ (b | d)


def arches(n):
    return n // 3, (n - 1) // 3, (n - 2) // 3, (n + 1) // 3


def salinity(raw):
    return (raw + 9) // 20, (raw + 10) // 20, round(raw / 20), (raw + 12) // 20


def manifest(tail, mark):
    return tail if mark else True, tail or True, tail.strip() if mark else True, tail.split('=')[0] if mark else True


def probes():
    for width in range(1, 6):
        for start in range(7):
            for last in range(start, 11):
                yield caption, sorted({s // width for s in range(start, last+1)}), [
                    list(range(start // width, limit)) for limit in caption(last+1, width)]
    for rows in permutations([(4, 5), (1, 5), (2, 3), (3, 9)]):
        pairs = [(p, -n) for n, p in rows]
        yield ballot, [3, 1, 4], [[-n for _, n in sorted(
            pairs, key=lambda pair: ballot(*pair)[i], reverse=True)[:3]] for i in range(4)]
    for byte in range(256):
        yield thermal, int.from_bytes(bytes([byte]), 'big', signed=True) // 8, thermal(byte >> 3)
    for total in range(201):
        cents = sum(1 for _ in range(0, total * 7, 100))
        yield ledger, total + cents, [total + v for v in ledger(7 * total + 50)]
    feed = list('abcdef')
    for i in range(6):
        for j in range(i, 6):
            yield marquee, feed[::-1][i:j+1], [feed[a:b][::-1] for a, b in marquee(6, i, j)]
    stays = [(1, 3), (1, 4), (3, 5)]
    for t in range(-1, 8):
        yield occupancy, sum(a <= t < d for a, d in stays), [
            a - b for a, b in zip(occupancy([1, 1, 3], t+1), occupancy([3, 4, 5], t+1))]
    for local in ({}, {0: None}, {0: 0}, {0: 9}):
        yield paint, local.get(0, 7), paint(0 in local, local.get(0), 7)
    for size in range(1, 6):
        crew = list(range(size))
        for shift in range(-10, 11):
            yield duty, crew[shift % size], [crew[::-1][i] for i in duty(size, shift+1)]
    for a, b, c, d in product(range(4), repeat=4):
        if not (a & c or b & d):
            yield relays, (a + c) ^ (b + d), relays(a, b, c, d)
    for length in range(1, 21):
        yield arches, sum(1 for _ in range(3, length, 3)), arches(length+1)
    for t in range(-65, 66):
        expected = int((Decimal(t) / 10).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
        yield salinity, expected, [(-v if t < 0 else v) for v in salinity(abs(t)*2)]
    for field in ('x', 'x=', 'x=y', 'x=  y ', 'x=a=b'):
        _, mark, tail = field.partition('=')
        yield manifest, field[2:] if '=' in field else True, manifest(tail, mark)


class Cases(unittest.TestCase):
    def test_frozen_screen(self):
        for content, digest in (
            ('\n'.join(c.prompt for c in CASES),
             '25fce9bc43eaf4a7a27a52db05edccc7fe50f6c8dc69801bf715a80177791f04'),
            ('\n'.join(EXAMPLES[c.id] for c in CASES),
             'ea7e68bf121797c52fd2846cc613d7d658fbac5cd2a0659060c605f44fa6548e'),
            (''.join(c.answer for c in CASES),
             'd90f2ad9f9593fe8b3a372933ced8f59cf4cb8df483b42d9db63f672567b0257'),
        ):
            self.assertEqual(sha256(content.encode()).hexdigest(), digest)

    def test_unique_repair(self):
        observations = list(probes())
        for case in CASES:
            with self.subTest(case=case.id):
                calls = [(fn, expected, options) for fn, expected, options in observations
                         if fn.__name__ == case.id]
                tree = ast.parse(inspect.getsource(calls[0][0]))
                options = tree.body[0].body[0].value.elts
                self.assertEqual([ast.dump(e) for e in options],
                                 [ast.dump(ast.parse(s, mode='eval').body) for s in case.choices])
                passing = [key for i, key in enumerate('ABCD')
                           if all(values[i] == expected for _, expected, values in calls)]
                self.assertEqual(passing, [case.answer])

    def test_layout_and_scoring(self):
        self.assertEqual(len({c.id for c in CASES}), 12)
        self.assertEqual(Counter(c.answer for c in CASES), Counter('ABCD' * 3))
        for case in CASES:
            self.assertEqual(case.prompt.count('# '), 2)
            for key, choice in zip('ABCD', case.choices):
                self.assertIn(f'{key}. {choice}', case.prompt)
                self.assertEqual(grade(case, key+'\n'), 'pass' if key == case.answer else 'wrong')
                ast.parse(case.source.replace('TODO', choice))
            for response in ('', 'A.', 'a', 'AB', 'Answer: C', None):
                self.assertEqual(grade(case, response), 'format')

    def test_visible_caller_examples(self):
        # Parse only the checked-in examples. Each oracle is independent of the menu.
        oracles = {
            'touched': lambda i, j, w: sorted({s // w for s in range(i, j+1)}),
            'podium': lambda rows: [n for n, p in sorted(rows, key=lambda r: (-r[1], r[0]))[:3]],
            'temperature': lambda b: int.from_bytes(bytes([b]), 'big', signed=True) // 8,
            'due': lambda items: sum(items) + len(range(0, sum(items)*7, 100)),
            'visible': lambda feed, i, j: feed[::-1][i:j+1],
            'occupied': lambda stays, t: sum(a <= t < d for a, d in stays),
            'resolve': lambda local, inherited: [local.get(i, v) for i, v in enumerate(inherited)],
            'on_call': lambda crew, shift: crew[shift % len(crew)],
            'differences': lambda old, new: sum(old) ^ sum(new),
            'bill': lambda paths: sum(len(range(3, len(path), 3)) for path in paths),
            'reading': lambda t: int((Decimal(t) / 10).quantize(Decimal('1'), rounding=ROUND_HALF_UP)),
            'parse': lambda field: tuple(field.split('=', 1)) if '=' in field else (field, True),
        }
        self.assertEqual(set(EXAMPLES), {case.id for case in CASES})
        for case in CASES:
            comparison = ast.parse(EXAMPLES[case.id], mode='eval').body
            self.assertIsInstance(comparison.ops[0], ast.Eq)
            call = comparison.left
            self.assertIn('def ' + call.func.id + '(', case.source)
            actual = oracles[call.func.id](*map(ast.literal_eval, call.args))
            self.assertEqual(actual, ast.literal_eval(comparison.comparators[0]))

    def test_example_coverage(self):
        # Post-freeze diagnostic only. Apply the handwritten options to each
        # visible example, independent of the model's response and score.
        outputs = {
            'caption': [list(range(stop)) for stop in caption(4, 4)],
            'ballot': next(values for fn, _, values in probes() if fn is ballot),
            'thermal': thermal(131 >> 3),
            'ledger': [100+c for c in ledger(750)],
            'marquee': ['abcdef'[a:b][::-1] for a, b in marquee(6, 1, 3)],
            'occupancy': [a-b for a, b in zip(occupancy([1, 1, 3], 4), occupancy([3, 4, 5], 4))],
            'paint': [list(x) for x in zip(paint(True, None, 7), paint(True, 0, 8),
                                           paint(False, None, 9))],
            'duty': ['EDCBA'[i] for i in duty(5, 0)],
            'relays': relays(1, 2, 2, 0),
            'arches': [a+b for a, b in zip(arches(4), arches(5))],
            'salinity': [-v for v in salinity(50)],
            'manifest': [('u', v) for v in manifest('', '=')],
        }
        counts = Counter()
        for case in CASES:
            check = ast.parse(EXAMPLES[case.id], mode='eval').body
            expected = ast.literal_eval(check.comparators[0])
            options = outputs[case.id]
            self.assertEqual(options['ABCD'.index(case.answer)], expected)
            counts[options.count(expected)] += 1
        self.assertEqual(counts, {1: 5, 2: 6, 3: 1})
