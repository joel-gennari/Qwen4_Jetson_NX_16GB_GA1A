"""Check the fixtures on the grading host. Never execute a response or parse it as code."""
from bisect import bisect_left, bisect_right
from collections import Counter
from itertools import combinations_with_replacement, permutations, product
import unittest

from quality.long65.confirmation import CASES


FIXED = {c['id']: c['fixed'] for c in CASES}
EXPECTED = {c['id']: c['expected'] for c in CASES}


class ConfirmationTests(unittest.TestCase):
    def test_cases(self):
        self.assertEqual(len(FIXED), 12)
        self.assertEqual(Counter(c['category'] for c in CASES), {'code': 6, 'other': 6})
        for c in CASES:
            with self.subTest(case=c['id']):
                self.assertEqual(set(c), {'id', 'category', 'turns', 'fixed', 'expected'})
                self.assertIsInstance(c['turns'], tuple)
                self.assertGreaterEqual(len(c['turns']), 2)
                self.assertTrue(all(t.strip() for t in c['turns']))
                self.assertTrue(c['expected'].strip())
                self.assertEqual(c['expected'], c['expected'].strip())

    def test_two_constants(self):
        # Enumerate every pair of digits using direct operations, never source text.
        def unique(key, valid):
            lines = []
            prefix, middle, suffix = FIXED[key].splitlines()[-1].strip().split('?')
            for a, b in product(range(10), repeat=2):
                if valid(a, b):
                    lines.append(f'{prefix}{a}{middle}{b}{suffix}')
            self.assertEqual(lines, [EXPECTED[key]])

        def strip(left, right):
            for n in range(1, 9):
                xs = list(range(n))
                for i, r in product(range(n), range(n + 2)):
                    want = [j for j in xs if abs(j - i) <= r]
                    if xs[max(0, i-r+left):i+r+right] != want:
                        return False
            return True

        cycle = (9, 10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8)
        unique('neighbours', strip)
        unique('dial', lambda a, b: all((n + a) % 12 + b == cycle[n % 12] for n in range(-50, 51)))

    def test_choices(self):
        # Handwritten counterparts to the four options. Reject a choice on any
        # counterexample, including cases where the old behaviour would pass.
        def unique(key, trials):
            letters = [row[0] for row in FIXED[key].splitlines() if row[0] in 'ABCD' and row[1:3] == '  ']
            self.assertEqual(letters, list('ABCD'))
            surviving = set(letters)
            for want, answers in trials:
                self.assertEqual(len(answers), len(letters))
                surviving.intersection_update(k for k, v in zip(letters, answers) if v == want)
            self.assertEqual(surviving, {EXPECTED[key]})

        def punchcard():
            for n, extra in product(range(20), repeat=2):
                want = sum(v % 6 == 0 for v in range(n+1, n+extra+1))
                yield want, (extra // 6, (n+extra) // 6, (n+extra) // 6 - n // 6,
                             int(n % 6 + extra >= 6))

        def tiebreak():
            for size in range(6):
                for marks in combinations_with_replacement(range(1, 5), size):
                    for page in range(6):
                        want = next((j for j, v in enumerate(marks) if v > page), size)
                        left, right = bisect_left(marks, page), bisect_right(marks, page)
                        yield want, (right, left, left + 1, min(size - 1, right))

        def dock():
            windows = list(combinations_with_replacement(range(6), 2))
            for (a, b), (c, d) in product(windows, repeat=2):
                want = bool(set(range(a, b)).intersection(range(c, d)))
                yield want, (a < d and c < b, max(a, c) <= min(b, d), a <= c < b, max(a, c) < min(b, d))

        def inventory():
            bins = list(product(('East', 'West'), ('blue', 'red'), range(3)))
            for n in range(4):
                for data in combinations_with_replacement(bins, n):
                    want = sum(any((d, c) == ('East', colour) and q > 0 for d, c, q in data)
                               for colour in ('blue', 'red'))
                    stocked = [c for d, c, q in data if d == 'East' and q > 0]
                    yield want, (len(stocked), len(set(stocked)), len({c for d, c, q in data if d == 'East'}),
                                 len({c for d, c, q in data if d == 'East' or q > 0}))

        unique('punchcard', punchcard())
        unique('tiebreak', tiebreak())
        unique('dock', dock())
        unique('inventory', inventory())

    def test_other(self):
        scores = {}
        for row in FIXED['pollen'].splitlines()[1:]:
            name, day, am, pm = row.split()
            if day == 'full':
                scores[name] = int(pm) - int(am)
        winners = [k for k, v in scores.items() if v == max(scores.values())]
        self.assertEqual(' '.join(winners), EXPECTED['pollen'])
        self.assertEqual(str(2 * (13 - 2) * 2 + 3 - 5), EXPECTED['parade'])

        first, second = FIXED['weatherboard'].rstrip('.').split('; ')
        new = second[0].upper() + second[1:] + '. ' + first + '.'
        self.assertEqual(new, EXPECTED['weatherboard'])

        owners = [ruby for ruby, pearl, amber, jade in permutations(('Dina', 'Hugo', 'Lee', 'Vera'))
                  if 'Dina' not in (ruby, pearl) and 'Hugo' in (ruby, jade) and amber == 'Lee']
        self.assertEqual(owners, [EXPECTED['jewels']])

        boxes = FIXED['shoebox'].split()
        boxes[1], boxes[4] = boxes[4], boxes[1]
        boxes.remove('K')
        boxes.insert(boxes.index('P') + 1, 'K')
        boxes[:3] = reversed(boxes[:3])
        self.assertEqual(''.join(boxes), EXPECTED['shoebox'])

        stamps = Counter()
        for row in FIXED['passport'].splitlines():
            room, *visitors = row.split()
            if room == 'Dye':
                self.assertEqual(visitors.pop(), 'Q')
            stamps.update(set(visitors))
        self.assertEqual(','.join(sorted(k for k, v in stamps.items() if v == 2)), EXPECTED['passport'])


if __name__ == '__main__':
    unittest.main()
