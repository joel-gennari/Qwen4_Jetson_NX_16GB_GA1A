"""Validate fixtures and compare the trickier oracles with independent methods."""
from fractions import Fraction
from itertools import product
import json
import unittest

from quality.adaptive47.cases import BANK, PUBLIC, cases, examples
from quality.adaptive47.tasks import TASKS


class FrozenCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {key: cases(key) + examples(key) for key in BANK}

    def test_schema(self):
        groups = ['state', 'optimization', 'constraints', 'arithmetic']
        self.assertEqual([t['group'] for t in TASKS], groups * 4)
        self.assertCountEqual([t['id'] for t in TASKS], BANK)
        self.assertCountEqual(PUBLIC, BANK)
        self.assertEqual(len({t['name'] for t in TASKS}), len(TASKS))
        for task in TASKS:
            key = task['id']
            with self.subTest(key=key):
                signature = task['prompt'].splitlines()[0]
                self.assertIn('def ' + task['name'] + '(', signature)
                hidden, visible = cases(key), examples(key)
                self.assertEqual(len(hidden), 64)
                self.assertEqual(len(visible), 5)
                self.assertEqual(json.loads(json.dumps(self.rows[key])), hidden + visible)
                self.assertEqual(len({json.dumps(args) for args, _ in self.rows[key]}), 69)
                for args, expected in self.rows[key]:
                    self.assertEqual(len(args), signature.count(',') + 1)
                    self.assertIs(type(expected), int)

    def test_hand_scored_checks(self):
        for key, (oracle, anchors) in BANK.items():
            for args, expected in anchors + PUBLIC[key]:
                with self.subTest(task=key, args=args):
                    before = json.dumps(args)
                    self.assertEqual(oracle(*args), expected)
                    self.assertEqual(json.dumps(args), before)

    def test_printer_states(self):
        for (jobs, setup), expected in self.rows['printers']:
            loads = {(0, 0, None, None)}
            for ink, a_time, b_time in jobs:
                new = set()
                for a, b, x, y in loads:
                    new.add((a + a_time + setup * (x not in (None, ink)), b, ink, y))
                    new.add((a, b + b_time + setup * (y not in (None, ink)), x, ink))
                loads = new
            self.assertEqual(min(max(a, b) for a, b, _, _ in loads), expected)

    def test_all_pass_start_dates(self):
        # Allow each individual pass to start on any travel day, even a covered one.
        for (days, passes), expected in self.rows['tickets']:
            dates = frozenset(days)
            costs = {frozenset(): 0}
            for span, price, uses in passes:
                for _ in range(uses):
                    for covered, cost in list(costs.items()):
                        for day in dates:
                            new = covered.union(t for t in dates if day <= t < day + span)
                            costs[new] = min(costs.get(new, 10**6), cost + price)
            self.assertEqual(costs.get(dates, -1), expected, (days, passes))

    def test_all_finger_choices(self):
        for (keys, switch), expected in self.rows['keypad']:
            best = None
            for choices in product((0, 1), repeat=len(keys)):
                fingers, cost = [0, 9], 0
                for finger, target in zip(choices, keys):
                    cost += abs(fingers[finger] - target)
                    fingers[finger] = target
                    if fingers[0] >= fingers[1]:
                        break
                else:
                    cost += switch * sum(a != b for a, b in zip(choices, choices[1:]))
                    if best is None or cost < best:
                        best = cost
            self.assertEqual(best, expected, (keys, switch))

    def test_fraction_by_long_division(self):
        for (num, den, base), expected in self.rows['digits']:
            seen = []
            remainder = abs(num) % den
            while remainder and remainder not in seen:
                seen.append(remainder)
                remainder = remainder * base % den
            actual = len(seen) - seen.index(remainder) if remainder else 0
            self.assertEqual(actual, expected)

    def test_average_by_clipped_trapezoids(self):
        for (samples, start, end), expected in self.rows['climate']:
            if not samples:
                self.assertEqual(expected, -99)
                continue
            extended = [[-1, samples[0][1]]] + samples + [[31, samples[-1][1]]]
            area = 0
            for (t, x), (u, y) in zip(extended, extended[1:]):
                a, b = max(t, start), min(u, end)
                if a < b:
                    slope = Fraction(y - x, u - t)
                    height_sum = 2*x + slope * (a + b - 2*t)
                    area += height_sum * (b-a) / 2
            self.assertEqual(area // (end - start), expected, (samples, start, end))

    def test_interleaved_track_prefixes(self):
        for (left, right, output), expected in self.rows['weave']:
            counts = {(0, 0, 0): 1}
            for note in output:
                following = {}
                for (i, j, run), n in counts.items():
                    if i < len(left) and note in (0, left[i]) and run < 2:
                        state = i + 1, j, max(run, 0) + 1
                        following[state] = following.get(state, 0) + n
                    if j < len(right) and note in (0, right[j]) and run > -2:
                        state = i, j + 1, min(run, 0) - 1
                        following[state] = following.get(state, 0) + n
                counts = following
            total = sum(v for (i, j, _), v in counts.items() if i == len(left) and j == len(right))
            self.assertEqual(total, expected, (left, right, output))

    def test_claims_by_color_relations(self):
        for (n, claims, count), expected in self.rows['claims']:
            # A claim of red implies equal colors. Blue implies different colors.
            possible = [bits for bits in product((0, 1), repeat=n)
                        if sum(bits) == count and
                        all((bits[a-1] == bits[b-1]) == color for a, b, color in claims)]
            forced = sum(all(column) for column in zip(*possible)) if possible else -1
            self.assertEqual(forced, expected)
