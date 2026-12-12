"""Cross-check all reference outcomes independently of the compact reference functions."""
from collections import Counter
from itertools import accumulate, combinations
import unittest

from quality.direct25.cases import BANK, cases
from quality.review27.replicate import FRESH, initial


def expected(xs, k):
    windows = [xs[i-k:i] for i in range(k, len(xs)+1)]
    levels = [x for x in set(xs) if x > 0]
    idx = range(len(xs))
    prefixes = [Counter(xs[:i+1]) for i in idx]
    return dict(
        skyline=sum(all(xs[j]+k <= xs[i] for j in range(i)) for i in idx),
        anchors=sum(len(xs)-1-xs[::-1].index(x)-xs.index(x) >= k for x in set(xs)),
        invoices=sum(s < -k or s > k for s in accumulate(xs)),
        local_min=sum(not any(0 < abs(i-j) <= k and xs[j] <= xs[i] for j in idx) for i in idx),
        renewals=sum(counts[x] % k == 0 for counts, x in zip(prefixes, xs)),
        busy_days=sum(all(w) and sum(w) >= 1 for w in windows),
        split_cost=min([abs(sum(xs)-sum(w)) for w in windows] or [0]),
        drift_fee=sum(abs(xs[i]-xs[i-1])-k for i in idx if i and abs(xs[i]-xs[i-1]) > k),
        bouquets=max((sum(pick) for pick in combinations(levels, k)), default=0),
        settled=sum(c.most_common(1)[0][1] == k for c in prefixes),
        reversal=sum(any(x != w[0] for x in w) and all(w[j] == w[-j-1] for j in range(k//2))
                     for w in windows),
        jump_back=sum(any(xs[j] > xs[i] and i-j >= k for j in idx) for i in idx))


class Confirmation(unittest.TestCase):
    def test_cases(self):
        self.assertEqual(len(initial()), 12)
        self.assertFalse(FRESH.keys() & BANK.keys())
        for name, fn in FRESH.items():
            direct, caller = cases(fn)
            self.assertEqual((len(direct), len(caller)), (42, 40))
            for (xs, k), value in direct:
                self.assertEqual(value, expected(xs, k)[name], name)
            for (xs, k), value in caller:
                want = expected(xs[::2], k)[name] - expected(xs[1::2], k)[name]
                self.assertEqual(value, want, name)
