"""Check the generated fixture, layout coverage and independent replay gates."""
import unittest

from build import source
from score import KINDS, SHAPES, MODES, qualified, score


def fixture():
    lines = []
    for p in (0, 1):
        lines += [f'pass {p}']
        lines += [f'resources {k} {m} 36 0 0' for k in KINDS for m in range(9)]
        lines += [f'parity {k} {n} {n*262144}' for k in KINDS for n in reversed(SHAPES)]
        for k in KINDS:
            for n in SHAPES:
                old = 900 if n == 2 else 1020
                new = 960 if n == 4 or not p else 999
                times = f'1000 {old} {new}' if p else f'1000 {old} 1002 990 {new} 1010 1000 995 980'
                lines += [f'timing {k} {n} {r} {times}' for r in range(18)]
                if not p:
                    lines.append(f'selected {k} {n} 4')
    return '\n'.join(lines+['complete'])+'\n'


class Replay(unittest.TestCase):
    def test_per_shape(self):
        rows = score(fixture())
        self.assertEqual(qualified(rows), {(k,n):m for k in KINDS for n,m in [(4,4),(2,1)]})
        rows['s',4] = (4, (1000,1020,1002,990,999), (1000,1020,960))
        self.assertNotIn(('s',4), qualified(rows))

    def test_reject_incomplete_or_wrong_winner(self):
        for before, after in [('selected xs 4 4', 'selected xs 4 3'), ('786432','111'),
                              ('pass 1','pass 2'), ('timing s 2 17','timing s 2 18'),
                              ('1020 999','1020 -2'), ('complete','complete\nextra')]:
            with self.subTest(before=before), self.assertRaises(ValueError):
                score(fixture().replace(before, after, 1))

    def test_generate(self):
        text = source()
        self.assertIn('m < modes;',text)
        self.assertIn('size*2*(modes-1)',text)
        self.assertIn('i*multiplier',text)
        self.assertEqual(text.count('case '), len(MODES))
        self.assertEqual(text.count('attributes('), len(MODES)+1)

    def test_tails_and_positions(self):
        for n in SHAPES:
            for group, interleave in [(m,False) for m in range(2,7)] + [(2,True),(4,True)]:
                pairs = [(tz if interleave else bz, row)
                         for bz in range(1 if interleave else n)
                         for tz in range(n if interleave else 1)
                         for x in range((1024+group-1)//group) for y in range(group)
                         for side in range(2) if (row:=2*(group*x+y)+side) < 2048]
                self.assertEqual(pairs, [(t,row) for t in range(n) for row in range(2048)])
