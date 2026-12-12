"""Check answers offline with trusted examples, never by evaluating prompt text."""
from bisect import bisect_right
from collections import Counter
from itertools import accumulate
import unittest

from quality.arrays17.cases import CASES


class ArrayCases(unittest.TestCase):
    def test_order_and_coverage(self):
        self.assertEqual(len(CASES), 24)
        self.assertEqual(len({name for name, *_ in CASES}), 24)
        self.assertEqual(len({prompt for _, _, prompt, _ in CASES}), 24)
        for start in (0, 1):
            self.assertEqual(Counter(category for _, category, *_ in CASES[start::2]),
                             dict(negative=3, ties=3, empty=3, boundary=3))

    def test_contract(self):
        for name, _, prompt, expected in CASES:
            with self.subTest(name=name):
                self.assertTrue(prompt.endswith(". Return only a JSON array."))
                self.assertTrue(prompt.isascii() and prompt.isprintable())
                self.assertLessEqual(len(prompt), 256)
                self.assertIs(type(expected), list)
                self.assertTrue(all(type(x) is int for x in expected))

    def test_answers(self):
        pairs = [(6, 1), (8, 3), (2, 3), (1, 1), (5, 2)]
        windows = [5, -2, 4, 0, 8, 1]
        words = ['red', 'p', 'wax', 'on', 'a', 'by']
        falling = [2, -1, -1, -6, 0, -2]
        counts = Counter([8, 2, 3, 3, 8, 6, 3, 2, 1])
        batches = [2, 9, 1, 5, 8, 0, 4]
        references = {
            "floor": [x // 4 for x in [-9, -8, -1, 0, 7]],
            "by_score": [i for i, _ in sorted(pairs, key=lambda p: -p[1])],
            "row_sums": [sum(row) for row in [[], [4, -8], [], [9]]],
            "windows": [sum(t) for t in zip(windows, windows[1:], windows[2:])],
            "remainder_order": sorted([8, 4, 0, 7, 2, -3], key=lambda x: x % 3),
            "odd_indices": [i for i, x in enumerate([1, -4, -3, 0, -1, 7, -9]) if x < 0 and x % 2],
            "insert_right": [bisect_right([1, 3, 3, 3, 8], x) for x in [0, 1, 3, 7, 8, 9]],
            "short_zip": [a + b for a, b in zip([6, 5], [])],
            "fallback": [min(row, default=7) for row in [[10], [], [4, -2], []]],
            "clipped": [max(-2, min(x, 3)) for x in [-5, -2, 0, 3, 4, -3]],
            "remainders": [x for x in range(-8, 7) if x % 4 == 3],
            "word_lengths": sorted(range(len(words)), key=lambda i: len(words[i])),
            "slice_bounds": [2, 5, 8, 11, 14, 17, 20][20:0:-2],
            "empty_count": [len(row) for row in [[], [0], [0, 0], [], [-1]] if row],
            "closest": sorted([6, 2, 4, 3, 5, 1], key=lambda x: abs(x - 4)),
            "falling": [b - x for x, b in zip(falling, falling[1:]) if b < x],
            "running": list(accumulate([-4, 6, -2, -3, 1])),
            "reverse_buckets": sorted([7, 3, 5, 1, 6, 2], key=lambda x: x // 4, reverse=True),
            "seed_only": list(accumulate([], initial=-2)),
            "half_open": sorted(set(range(1, 5)) ^ set(range(3, 7))),
            "first_seen": [x for x, _ in counts.most_common()],
            "negative_mod": [n % -3 for n in [-5, -3, -1, 0, 1, 5]],
            "batches": [sum(batches[i:i+3]) for i in range(0, len(batches), 3)],
            "row_ids": [i for i, row in enumerate([[], [-1, 2], [], [3], []]) for x in row],
        }
        self.assertEqual(set(references), {name for name, *_ in CASES})
        for name, _, _, answer in CASES:
            with self.subTest(name=name):
                self.assertEqual(answer, references[name])
