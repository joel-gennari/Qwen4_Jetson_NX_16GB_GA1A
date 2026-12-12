from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from jetson.round8 import scratch, score


class ScratchTests(unittest.TestCase):
    def test_scratch_boundary(self):
        folder = ROOT/'dot-experiment/next'
        kernel = scratch.candidate((folder/'single.cuh').read_text())
        self.assertEqual(kernel.count('__syncthreads()'),2)
        self.assertIn('s2048+16*pitch',kernel)
        self.assertIn('separate2048(',kernel)
        driver = scratch.probe((folder/'probe.cu').read_text())
        self.assertIn('single2048<4><<<grid,threads,18944>>>',driver)
        self.assertIn('separate2048<4><<<grid,threads,20480>>>',driver)
        self.assertIn('launch(0,n)',driver)
        self.assertIn('launch(m,4)',driver)
        self.assertIn('r=-4;r<16',driver)
        self.assertEqual(16*1184+3*4*32*4,20480)

    def test_timing_records(self):
        data = ''.join(f'OK rows {n} parity scratch\n'+f'{n} 100 98\n'*16
                       for n in (12288,65536,248320))
        self.assertEqual(len(list(score.score(data))),3)
        for bad in [data[1:],data[:-10],data+'extra',data.replace('98','nan'),data.replace('98','0')]:
            with self.assertRaises(ValueError):
                list(score.score(bad))
