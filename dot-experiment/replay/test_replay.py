import unittest
from pathlib import Path

from build import generate
from score import score


class ReplayTest(unittest.TestCase):
    def test_source_mismatch(self):
        with self.assertRaises(ValueError):
            generate(b'changed')

    def test_rotations(self):
        lines = [f'kernel {fn} registers 108 local_bytes 0'
                 for fn in ('gated_delta_net_cuda','by_head','five_blocks')]
        lines.append('parity 40 OK')
        lines += [f'{n} {i} 100 110 91' for n in (0,2,4) for i in range(18)]
        text = '\n'.join(lines+['complete'])
        self.assertEqual([row[1:4] for row in score(text)],[(100,110,91)]*3)
        for old,new in [('40 OK','39 OK'),('4 17','4 16'),('110','nan'),(' 91',' -2'),
                        ('bytes 0','bytes 4'),('complete',''),('2 0 100 110 91\n','')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                score(text.replace(old,new,1))

    def test_recorded_gate(self):
        data = Path(__file__).resolve().parents[2]/'results/2026-12-12/lab-11/gdn.txt'
        result = score(data.read_text())
        self.assertTrue(all(row[4]<0 and row[5]>=1 for row in result))
