"""Check the held-out task bank without any model answers."""
import itertools
import json
import unittest

from quality.decomp45.cases import BANK, cases, crate, mosaic, ribbon
from quality.decomp45.tasks import TASKS


class FrozenCases(unittest.TestCase):
    def test_schema(self):
        self.assertEqual(len(TASKS), 12)
        self.assertCountEqual([t['group'] for t in TASKS], ['explicit', 'context'] * 6)
        self.assertCountEqual([t['id'] for t in TASKS], BANK)
        for task in TASKS:
            slug = task['id']
            signature = task['prompt'].splitlines()[0]
            self.assertIn('def ' + task['name'] + '(', signature)
            rows = cases(slug)
            self.assertEqual(json.loads(json.dumps(rows)), cases(slug))
            self.assertEqual(len(rows), 84)
            self.assertEqual(len({json.dumps(args) for args, _ in rows}), 84)
            for args, expected in rows:
                self.assertEqual(len(args), signature.count(',') + 1)
                self.assertIs(type(expected), int)

    def test_hand_checked_cases(self):
        for slug, (oracle, edges) in BANK.items():
            for args, expected in edges:
                with self.subTest(slug=slug, args=args):
                    self.assertEqual(oracle(*args), expected)

    def test_small_necklaces_exhaustively(self):
        for size in range(2, 6):
            for n in range(1, 4):
                sequences = list(itertools.product(range(n), repeat=size))
                legal = [s for s in sequences if all(x != s[i-1] for i, x in enumerate(s))]
                for s in sequences:
                    best = min((sum(a != b for a, b in zip(s, t)) for t in legal), default=-1)
                    self.assertEqual(mosaic(list(s), n), best)

    def test_small_shipments_all_partitions(self):
        for weights in itertools.product([1, 2, 4], repeat=5):
            for cap in [3, 5, 8]:
                possible = []
                for mask in range(16):
                    edges = [0] + [i+1 for i in range(4) if mask & (1 << i)] + [5]
                    batches = [weights[a:b] for a, b in zip(edges, edges[1:])]
                    if max(map(sum, batches)) <= cap:
                        possible.append(sum(5 if len(b) == 1 else 3 + max(b) - min(b)
                                            for b in batches))
                self.assertEqual(crate(list(weights), cap), min(possible, default=-1))

    def test_small_ribbons_all_cut_orders(self):
        for sizes in itertools.product([1, 2, 4], repeat=5):
            prices = {sum(sizes): 0}
            for order in itertools.product([0, -1], repeat=5):
                left = list(sizes)
                price = 0
                for end in order:
                    price += sum(left)
                    left.pop(end)
                    total = sum(left)
                    prices[total] = min(price, prices.get(total, price))
            for target in range(sum(sizes) + 2):
                self.assertEqual(ribbon(list(sizes), target), prices.get(target, -1))
