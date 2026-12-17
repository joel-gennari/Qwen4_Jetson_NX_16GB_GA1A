from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

import bundle
import report


def synthetic(slow):
    result = []
    for k, rows, _ in bundle.SHAPES:
        result.append(f'shape {k} {rows}')
        for s in range(2):
            for layout, pad in enumerate((1,0,3)):
                result.append(f'parity {s} {layout} {rows*160} {(32+5*pad)*36} 960')
                if layout == 1:
                    win = 120 if s and slow else 75
                    result.extend(f'timing {s} {r} 100 {win}'+' 95'*7 for r in range(24))
    return '\n'.join(result+['complete'])


class Dense(unittest.TestCase):
    def test_selection(self):
        self.assertEqual(report.score(synthetic(False))['mode'], 1)
        self.assertEqual(report.score(synthetic(True))['mode'], 0)
        for pattern in ('parity 1 2', 'complete', 'timing 1 23', '960'):
            with self.assertRaises(ValueError):
                report.score(synthetic(False).replace(pattern,'bad',1))

    def test_layout(self):
        for k, rows, _ in bundle.SHAPES:
            for warps, _, _, _ in bundle.MODES:
                self.assertEqual(rows % warps, 0)
            for lane in range(32):
                for half in range(2):
                    native = [(t//8, 4*(t%8)) for t in range(lane+32*half,k//32,64)]
                    self.assertEqual(native, [(b+4*half+(lane>>3), 4*(lane&7)) for b in range(0,k//256,8)])
            self.assertEqual({8*b+sub for b in range(k//256) for sub in range(8)}, set(range(k//32)))

    def test_build(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/'run'
            bundle.bundle(out)
            subprocess.run(['bash','-n',out/'run'],check=True)
            self.assertIn('trap restore EXIT',(out/'run').read_text())
            self.assertEqual((out/'run').read_text().count('tune/monitor.py'), 2)
            src = (out/'fixture.inc').read_text()
            self.assertEqual(src.count('dense117<'),8)
            self.assertNotIn('@',src)
            self.assertEqual(src.count('trial117<'),9)
            self.assertIn('mul_mat_vec_q<GGML_TYPE_IQ4_XS,5,false,false,false>',src)
            self.assertIn('k < K/32',src)
            self.assertIn('k < K/256',src)
