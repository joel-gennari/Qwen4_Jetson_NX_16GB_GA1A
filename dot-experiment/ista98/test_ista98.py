from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import unittest

import bundle
import report


class Down(unittest.TestCase):
    def test_mask(self):
        for bits in range(16):
            spread = bits * 0x10204080
            for i in range(4):
                self.assertEqual((spread >> (8*i+7)) & 1, (bits >> i) & 1)

    def test_probe(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/'lab'
            bundle.bundle(out)
            subprocess.run(['bash','-n',out/'run'], check=True)
            run = (out/'run').read_text()
            for key in ['flock -n 9','trap restore EXIT','start 9>&-', 'ga1a_os.smoke']:
                self.assertIn(key, run)
            self.assertEqual(run.count('tune/monitor.py'), 2)
            probe = (out/'fixture.inc').read_text()
            self.assertIn('mul_mat_vec_q_moe<type,2,false>', probe)
            self.assertEqual(probe.count('down98<'), len(bundle.MODES))
            self.assertNotIn('IQ2', probe)

    def test_holdout(self):
        times = {(s, i):[100, 80, 75]+[100]*9 for s in (0, 1) for i in (24, 40)}
        self.assertEqual(report.select(times), 2)
        times[1,40][2] = 101
        self.assertEqual(report.select(times), 0)
        with self.assertRaises(ValueError):
            report.score('complete')
