"""Independent Python references for the replication bank."""
from collections import Counter
from itertools import product
from math import prod
import unittest

from quality.arrays17.cases import CASES as FIRST
from quality.arrays17.replication import CASES
from quality.round16.cases import TASKS
from quality.round16.holdout import HOLDOUT


class ReplicationCases(unittest.TestCase):
    def test_independent(self):
        names = {name for name, *_ in CASES}
        prompts = {prompt for _, _, prompt, _ in CASES}
        self.assertEqual(len(CASES), 16)
        self.assertEqual(len(names), 16)
        self.assertEqual(len(prompts), 16)
        self.assertTrue(names.isdisjoint(t[0] for t in FIRST + TASKS + HOLDOUT))
        self.assertTrue(prompts.isdisjoint(t[2] for t in FIRST))
        self.assertTrue(prompts.isdisjoint(t[1] for t in TASKS + HOLDOUT))

    def test_order_and_format(self):
        for start in (0, 1):
            self.assertEqual(Counter(category for _, category, *_ in CASES[start::2]),
                             dict(negative=2, ties=2, empty=2, boundary=2))
        for name, _, prompt, answer in CASES:
            with self.subTest(name=name):
                self.assertTrue(prompt.endswith(". Return only a JSON array."))
                self.assertTrue(prompt.isascii() and prompt.isprintable())
                self.assertLessEqual(len(prompt), 256)
                self.assertIs(type(answer), list)
                self.assertTrue(all(type(x) is int for x in answer))

    def test_answers(self):
        left = [(1, 4), (2, 8), (2, 3), (5, 7)]
        right = [(1, 9), (2, 1), (4, 6)]
        rows = [[], [5], [0], [], [-1, 1]]
        signs = [4, -2, -5, 0, 3, -1, 7]
        scores = [4, 6, 6, 1, 7, 7]
        items = [8, 2, 5, 7, 3]
        words = ['Bee', 'ant', 'ANT', 'bee', 'Cat']
        it = iter([0, 4])
        peaks = [6, 2, 2, 3, 1, 4]
        answers = {
            "overlap": [i for i in range(7) if 'abababa'.startswith('aba', i)],
            "products": [prod(r) for r in [[], [-2, 3], [0], [], [3, 4]]],
            "round_even": [round(x) for x in [-3.5, -2.5, -1.5, -0.5, 1.5, 2.5]],
            "merge": [v for k, v in sorted(left + right, key=lambda pair: pair[0])],
            "vacuous": [i for i, row in enumerate(rows) if all(x > 0 for x in row)],
            "range_members": [int(x in range(2, 12, 3)) for x in [1, 2, 4, 8, 11, 12, 14]],
            "popcount": sorted([12, 9, 8, 15, 3, 1], key=lambda x: bin(x).count('1')),
            "crossings": [i for i in range(1, len(signs)) if signs[i-1] * signs[i] < 0],
            "last_record": [max(range(n), key=lambda i: (scores[i], i)) for n in range(1, len(scores)+1)],
            "complement": [~x for x in [-4, -1, 0, 1, 6]],
            "pop_order": [items.pop(0), items.pop(-1), items.pop(1), len(items)],
            "unpaired": [b for a, b in product([4, 8], [])],
            "integer_parse": [int(s, 2) for s in ['-11', '+10', '001', '-100', '0']],
            "alphabet": sorted(range(len(words)), key=lambda i: words[i].lower()),
            "exhaustion": [next(it, -1), next(it, -1), next(it, -1), next(it, -2)],
            "peak_edges": [i for i, x in enumerate(peaks)
                           if (i == 0 or x > peaks[i-1]) and (i == len(peaks)-1 or x > peaks[i+1])],
        }
        self.assertEqual(set(answers), {name for name, *_ in CASES})
        for name, _, _, answer in CASES:
            with self.subTest(name=name):
                self.assertEqual(answer, answers[name])
