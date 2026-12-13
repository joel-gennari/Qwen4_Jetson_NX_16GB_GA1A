"""Check inputs and reference outcomes independently of generated solutions."""
from itertools import combinations, pairwise, product
import json
import unittest

from quality.plan46.cases import BANK, PUBLIC, cases, examples, posters, rotor, switchback
from quality.plan46.tasks import TASKS


class FrozenCases(unittest.TestCase):
    def test_schema(self):
        self.assertEqual([task['group'] for task in TASKS], ['explicit', 'context'] * 6)
        self.assertCountEqual([task['id'] for task in TASKS], BANK)
        self.assertCountEqual(PUBLIC, BANK)
        for task in TASKS:
            key = task['id']
            signature = task['prompt'].splitlines()[0]
            self.assertIn('def ' + task['name'] + '(', signature)
            hidden, visible = cases(key), examples(key)
            self.assertEqual(len(hidden), 84)
            self.assertEqual(len(visible), 5)
            rows = hidden + visible
            self.assertEqual(json.loads(json.dumps(rows)), cases(key) + examples(key))
            self.assertEqual(len({json.dumps(args) for args, _ in rows}), 89)
            for args, expected in rows:
                self.assertEqual(len(args), signature.count(',') + 1)
                self.assertIs(type(expected), int)

    def test_anchors(self):
        for key, (oracle, anchors) in BANK.items():
            for args, expected in anchors:
                with self.subTest(key=key, args=args):
                    self.assertEqual(oracle(*args), expected)

    def test_public_expectations(self):
        answers = {
            'gallery': [18, 17, 8, 9, 0],
            'shelf': [4, 3, 4, 3, 3],
            'crossing': [0, 1, -1, 9, 4],
            'gradient': [2, 1, 2, 2, 0],
            'quarry': [4, 1, 1, 0, 0],
            'radio': [1, 2, 1, 2, 2],
            'bubbles': [2, 1, 2, 3, 0],
            'rotor': [10, 5, 13, 3, 8],
            'switchback': [4, 4, 2, 1, 4],
            'locker': [2, 2, 0, 2, 1],
            'posters': [12, 8, 17, 2, 4*10**9],
            'studio': [3, 1, 3, 3, 1],
        }
        self.assertCountEqual(answers, PUBLIC)
        for key, values in answers.items():
            self.assertEqual([v for _, v in examples(key)], values, key)

    def test_small_schedules_all_subsets(self):
        for (shows, limit), expected in examples('gallery') + cases('gallery'):
            if len(shows) > 10:
                continue
            best = 0
            for count in range(1, limit+1):
                for selected in combinations(sorted(shows), count):
                    if all(a[1] <= b[0] and a[2] != b[2] for a, b in pairwise(selected)):
                        best = max(best, sum(show[3] for show in selected))
            self.assertEqual(expected, best)

    def test_all_dial_directions(self):
        for targets in product(range(4), repeat=4):
            steps = [b-a for a, b in pairwise((0,) + targets) if a != b]
            for penalty in [0, 1, 10]:
                costs = []
                for signs in product((-1, 1), repeat=len(steps)):
                    travel = sum(d*s % 4 for d, s in zip(steps, signs))
                    turns = sum(a != b for a, b in pairwise(signs))
                    costs.append(travel + penalty*turns)
                self.assertEqual(rotor(list(targets), 4, penalty), min(costs))

    def test_all_short_subsequences(self):
        for levels in product((-1, 0, 2), repeat=5):
            for delta in [1, 2, 3]:
                best = 1
                for n in range(2, 6):
                    for readings in combinations(levels, n):
                        changes = [b-a for a, b in pairwise(readings)]
                        if (min(map(abs, changes)) >= delta and
                                all(a*b < 0 for a, b in pairwise(changes))):
                            best = n
                self.assertEqual(switchback(list(levels), delta), best)

    def test_small_layers_by_unit_cells(self):
        intervals = list(combinations(range(3), 2))
        choices = [[l, b, r, t] for (l, r), (b, t) in product(intervals, repeat=2)]
        for rects in product(choices, repeat=3):
            painted = set()
            for l, b, r, t in rects:
                painted.symmetric_difference_update(product(range(l, r), range(b, t)))
            self.assertEqual(posters(list(rects)), len(painted))
