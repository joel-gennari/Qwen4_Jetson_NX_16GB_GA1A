from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from bundle import bundle, MODES, previous


def tree(xs):
    while len(xs)>1:
        half = len(xs)//2
        xs = list(zip(xs[:half],xs[half:],strict=True))
    return xs[0]


class Tensor(unittest.TestCase):
    def test_reduction_tree(self):
        for warps, _, stagex, stagey in MODES:
            groups = [tree(list(range(w,32,warps))) for w in range(warps)]
            self.assertEqual(tree(groups),tree(list(range(32))))
            for k, rows, _ in previous.SHAPES:
                self.assertEqual(rows%16,0)
                ram = 16*(k//256)*136*stagex + 5*(k//32)*36*stagey + warps*80*4 + 8
                self.assertLessEqual(ram,49152)
        slots = [16*(2*(lane%4)+p%2)+lane//4+8*(p//2)
                 for lane in range(32) for p in range(4) if 2*(lane%4)+p%2 < 5]
        self.assertEqual(sorted(slots),list(range(80)))

    def test_build(self):
        with TemporaryDirectory() as d:
            out = Path(d)/'trial'
            bundle(out)
            subprocess.run(['bash','-n',out/'run'],check=True)
            src = (out/'fixture.inc').read_text()
            self.assertEqual(src.count('dense119<'),8)
            self.assertEqual(src.count('dim3(rows119/16)'),8)
            self.assertIn('119041 : 119017',src)
