import itertools
from pathlib import Path
import unittest

from build import BANKS, selector, table
from score import qualified, score, VARIANTS


def fixture():
    rows = [f'resources {i} 61 {8192 if i>=4 else 0} 0' for i in range(7)]
    for p in (0,1):
        for n in (5,4):
            rows += [f'dots {p} {n} 32768',f'parity {p} {n} {n*8192*(1 if p else 6)}']
            times = ('100 85' if n==5 else '100 86') if p else '100 89 88 84 85 89 90'
            rows += [f'timing {p} {n} {r} {times}' for r in range(20 if p else 14)]
            if not p:
                rows.append(f'selected {n} 3')
    return '\n'.join(rows+['complete'])+'\n'


class Probe(unittest.TestCase):
    def test_all_ternary_groups(self):
        bank = b''.join(w.to_bytes(4,'little') for w in BANKS)
        for digits in itertools.product(range(3),repeat=8):
            grid = bytes(a | (b << 4) for a,b in zip(digits[:4],digits[4:]))
            word = selector(int.from_bytes(grid,'little'))
            for sign in (0,1):
                perm = word | (sign*0x44444444)
                got = bytes(bank[(perm >> (4*j)) & 15] for j in range(8))
                expected = bytes((8*(x-1)+1-2*sign)&255 for x in digits)
                self.assertEqual(got,expected)
        with self.assertRaises(ValueError):
            selector(3)

    def test_grid_validation(self):
        prefix = '#define IQ1M_DELTA 0.125f\nGGML_TABLE_BEGIN(uint32_t, iq1s_grid_gpu, NGRID_IQ1S)'
        header = prefix+'0x1020,'*2048+'GGML_TABLE_END()'
        self.assertEqual(table(header).count('0x'), 2048)
        with self.assertRaises(ValueError):
            table(header.replace('0x1020,','',1))

    def test_replay_gate(self):
        self.assertEqual(qualified(score(fixture())), {5:(4,2,1)})
        self.assertFalse(qualified(score(fixture().replace('84 85','86 87'))))
        source = (Path(__file__).parent/'probe.inc').read_text()
        for i,(w,s,m) in enumerate(VARIANTS,1):
            self.assertIn(f'case {i}: TILE({w},{s},{m})', source)

    def test_bad_evidence(self):
        for first, second in [('32768','0'), ('245760','1'), ('8192','0'), ('selected 5 3','selected 5 4'),
                              ('timing 1 5 7','timing 1 5 8'), ('100 85','100 nan'), ('complete','')]:
            with self.subTest(change=first), self.assertRaises(ValueError):
                score(fixture().replace(first,second,1))
