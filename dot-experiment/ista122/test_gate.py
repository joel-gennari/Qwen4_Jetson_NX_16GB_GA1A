from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
import bundle
import report


class Gate(unittest.TestCase):
    def test_indices(self):
        for h in range(65536):
            top = [(h >> (3*i))&7 for i in range(4)]
            self.assertEqual(sum(v << (3*i) for i,v in enumerate(top)),h&4095)
            self.assertEqual(((h>>11)&14)+1, 2*((h>>12)&7)+1)

    def test_fixture(self):
        with TemporaryDirectory() as d:
            out = Path(d)/'run'
            bundle.bundle(out)
            subprocess.run(['bash','-n',out/'run'],check=True)
            src = (out/'fixture.inc').read_text()
            self.assertIn('122041 : 122017',src)
            self.assertIn('__float2half(d*total)',src)
            self.assertEqual(src.count('gate122<'),len(bundle.MODES))
            self.assertIn('GGML_TYPE_IQ1_S,block_iq1_s',src)
            self.assertIn('mul_mat_vec_q_moe<type,2,true>',src)
            self.assertNotIn('iq2_xs',bundle.tile())
            self.assertEqual(bundle.MODES,report.previous.MODES)
