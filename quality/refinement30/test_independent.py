"""Second reading of the twelve issues, written before inspecting the primary grader."""
from collections import Counter
from itertools import combinations, groupby, product
import unittest


def expected(xs, k):
    weeks = {}
    sold = set()
    prices = []
    sizes = []
    seats = 0
    blocked = False
    high = 0
    crates = set()
    previous = {}
    gaps = 0
    for day, value in enumerate(xs):
        week = day // k
        weeks[week] = weeks.get(week, 0) + value
        if value < 0 and -value in xs[max(day - k, 0):day]:
            sold.add(-value)
        if value > 0:
            prices.append(value)
            if not blocked:
                if value + seats > k:
                    blocked = True
                else:
                    seats += value
            crates.add(value)
        if day < k:
            sizes.append(sum(xs[:day + 1]))
        if day >= k and value > 0 and k * value > sum(xs[day - k:day]):
            high += 1
        if value in previous and day - previous[value] > k:
            gaps += 1
        previous[value] = day

    offline = [len(list(group)) for online, group in groupby(xs, lambda x: x > 0)
               if not online]
    if xs and xs[-1] <= 0:
        offline.pop()
    discounts = [min(group) for group in zip(*[iter(prices)] * k)]
    best = max(((size, i) for i, size in enumerate(sizes, 1)), default=(0, 0))
    offers = Counter(prices)
    for _ in range(min(k, len(prices))):
        offers[max(offers)] -= 1
        offers = +offers
    left = len(xs) - k
    spread = (min(max(group) - min(group) for group in combinations(xs, left))
              if left > 0 else 0)
    matches = [i for i in range(len(xs) - k + 1)
               if min(xs[i:i+k]) < 0 < sum(xs[i:i+k])]
    return dict(overtime=sum(max(0, n - 40) for n in weeks.values()),
                returns_due=len(sold), promo=sum(discounts), queue_peak=best[1],
                restart=sum(n >= k for n in offline),
                payout=max(0, sum(xs) - sum(offers.elements())),
                seating=seats, alerts=high,
                bins_used=sum(len(range(0, n, k)) for n in crates),
                spread=spread, campaign=min(matches, default=-1), visit_gap=gaps)


class IssueTests(unittest.TestCase):
    def compare(self, samples):
        from quality.refinement30.cases import BANK
        for xs, k in samples:
            answers = expected(list(xs), k)
            self.assertEqual(BANK.keys(), answers.keys())
            for name, fn in BANK.items():
                self.assertEqual(fn(list(xs), k), answers[name], (name, xs, k))

    def test_all_fixtures(self):
        from quality.refinement30.cases import BANK, cases, fixtures
        samples = fixtures()
        self.assertEqual(len(samples), 82)
        for name, fn in BANK.items():
            direct, caller = cases(fn)
            self.assertEqual([pair for pair, _ in direct + caller], samples)
            self.assertEqual(len(direct), 42)
            for (xs, k), score in direct:
                self.assertEqual(score, expected(xs, k)[name])
            for (xs, k), score in caller:
                even = [item for i, item in enumerate(xs) if i % 2 == 0]
                odd = [item for i, item in enumerate(xs) if i % 2 == 1]
                self.assertEqual(score, expected(even, k)[name] - expected(odd, k)[name])

    def test_small_domain(self):
        self.compare((xs, k) for n in range(5)
                     for xs in product((-2, -1, 0, 1, 2, 41), repeat=n)
                     for k in range(1, 6))
