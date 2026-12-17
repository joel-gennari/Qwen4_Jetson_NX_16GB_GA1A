from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from bundle import bundle, MODES, previous


class Rows(unittest.TestCase):
    def test_shared_layout(self):
        with TemporaryDirectory() as d:
            out = Path(d)/'lab'
            bundle(out)
            src = (out/'fixture.inc').read_text()
            subprocess.run(['bash','-n',out/'run'],check=True)
            self.assertEqual(src.count('dense118<'),8)
            self.assertIn('118041 : 118017', src)
            for w, _, tile, _ in MODES:
                self.assertIn(f'dim3(rows118/{w*tile}),dim3(32,{w})',src)
                for _, rows, _ in previous.SHAPES:
                    written = [(b*w+warp)*tile+i for b in range(rows//(w*tile))
                               for warp in range(w) for i in range(tile)]
                    self.assertEqual(written, list(range(rows)))
                    self.assertEqual([r&1 for r in written], [0,1]*(rows//2))
