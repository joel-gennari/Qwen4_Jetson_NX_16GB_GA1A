"""Validate the sealed second bank and cross-check with independent small searches."""
from itertools import combinations, permutations, product
import json
import unittest

from quality.decomp45.holdout import TASKS
from quality.decomp45.holdout_cases import BANK, cases, mixdown, postbag, stitch
from quality.decomp45.tasks import TASKS as FIRST


class Holdout(unittest.TestCase):
    def test_bank(self):
        self.assertEqual(len(TASKS), 8)
        self.assertCountEqual([t['group'] for t in TASKS], ['explicit', 'context'] * 4)
        self.assertCountEqual([t['id'] for t in TASKS], BANK)
        self.assertFalse(set(BANK).intersection(t['id'] for t in FIRST))
        for t in TASKS:
            signature = t['prompt'].splitlines()[0]
            self.assertIn('def ' + t['name'] + '(', signature)
            rows = cases(t['id'])
            self.assertEqual(json.loads(json.dumps(rows)), cases(t['id']))
            self.assertEqual(len(rows), 84)
            self.assertEqual(len({json.dumps(args) for args, _ in rows}), 84)
            for args, expected in rows:
                self.assertEqual(len(args), signature.count(',') + 1)
                self.assertIs(type(expected), int)

    def test_anchors(self):
        for slug, (oracle, anchors) in BANK.items():
            for args, expected in anchors:
                with self.subTest(slug=slug, args=args):
                    self.assertEqual(oracle(*args), expected)

    def test_postbag_all_paths(self):
        # Enumerate chains in arbitrary input order, ignoring the time rule until formed.
        routes = [[2, 3], [3, 4], [0, 1], [1, 2], [0, 2]]
        paths = [seq for n in (3, 4) for seq in permutations(range(len(routes)), n)
                 if routes[seq[0]][0] == 0 and routes[seq[-1]][1] == 4
                 and all(routes[a][1] == routes[b][0] for a, b in zip(seq, seq[1:]))]
        for stamps in product(range(3), repeat=len(routes)):
            arrivals = []
            for seq in paths:
                times = [stamps[i] for i in seq]
                if times == sorted(times) and len(times)-len(set(times)) <= 1:
                    arrivals.append(times[-1])
            self.assertEqual(postbag(stamps, routes, 4), min(arrivals, default=-1))

    def test_stitch_all_subsets(self):
        values = [1, -3, -4, 5, 2, -7]
        edges = list(combinations(range(6), 2))
        for colors in product(range(2), repeat=len(values)):
            best = 0
            for n in range(1, 4):
                for seams in combinations(edges, n):
                    if len({i for seam in seams for i in seam}) != 2*n:
                        continue
                    if any(colors[i] == colors[j] for i, j in seams):
                        continue
                    if any(a < b < c < d for (a, c), (b, d) in combinations(seams, 2)):
                        continue
                    best = max(best, sum(values[i]*values[j] - j + i + 1 for i, j in seams))
            self.assertEqual(stitch(values, colors), best)

    def test_mixdown_all_moves(self):
        def walk(a, b, cost=0):
            if not a and not b:
                yield cost
            if a:
                yield from walk(a[1:], b, cost+2)
            if b:
                yield from walk(a, b[1:], cost+3)
            if a and b:
                yield from walk(a[1:], b[1:], cost+4*(a[0] != b[0]))
            if len(a) >= 2 and a[:2] == b[:2][::-1]:
                yield from walk(a[2:], b[2:], cost+1)

        for a, b in product(list(product(range(2), repeat=3)), repeat=2):
            self.assertEqual(mixdown(a, b), min(walk(a, b)))
