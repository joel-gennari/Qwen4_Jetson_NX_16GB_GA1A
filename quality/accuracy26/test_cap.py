from itertools import combinations
import json
import unittest

from quality.accuracy26.new_cases import NEW
from quality.direct25.cases import cases


def oracle(name, xs, k):
    positions = range(len(xs))
    if name == 'rent':
        prices = [max(0, x-k) for x in xs]
        return sum(min(prices[i-1:i+1]) for i in positions if i % 2)
    if name == 'calm':
        return sum(all(abs(x-y) < k for x, y in combinations(xs[i:j+1], 2))
                   for i in positions for j in positions if i <= j)
    if name == 'runner_up':
        windows = [xs[i-k:i] for i in range(k, len(xs)+1)]
        return sum(max((x for x in w if x < max(w)), default=0) for w in windows)
    if name == 'ping':
        return sum(any(0 < i-j <= k and xs[j] < x for j in positions)
                   and any(0 < j-i <= k and xs[j] < x for j in positions)
                   for i, x in enumerate(xs))
    if name == 'latches':
        indices = [[i for i in positions if xs[i] == x] for x in set(xs)]
        return sum(len(ii) >= k and not (min(ii) % 2 or max(ii) % 2) for ii in indices)
    if name == 'excess':
        return sum(max(0, x-sum(xs[j] for j in positions if 0 < i-j <= k)) for i, x in enumerate(xs))
    raise ValueError(name)


class Fresh(unittest.TestCase):
    def test_answers(self):
        for name, fn in NEW.items():
            direct, callers = cases(fn)
            self.assertEqual((len(direct), len(callers)), (42, 40))
            for (xs, k), expected in direct:
                self.assertEqual(oracle(name, xs, k), expected)
            for (xs, k), expected in callers:
                self.assertEqual(oracle(name, xs[::2], k)-oracle(name, xs[1::2], k), expected)


class FollowUp(unittest.TestCase):
    def setUp(self):
        from quality.accuracy26.cap import ROOT
        self.root = ROOT
        self.data = json.loads((ROOT/'cap.json').read_text())

    def test_replay(self):
        from quality.accuracy26.cap import evaluate
        result = evaluate(self.data, self.root)
        self.assertEqual(result, json.loads((self.root/'cap_summary.json').read_text()))
        self.assertEqual(result['replay']['cap']['requests'], 8)
        self.assertEqual(result['fresh']['cap']['requests'], 6)

    def test_reject(self):
        from copy import deepcopy
        from quality.accuracy26.cap import evaluate
        for change in [dict(peak=4), dict(cap=-1), dict(route='coding'), dict(observed=True),
                       dict(prompt_sha256=''), dict(proposed=0), dict(cached=5)]:
            data = deepcopy(self.data)
            data['rows'][1].update(change)
            with self.assertRaises(ValueError):
                evaluate(data, self.root)
