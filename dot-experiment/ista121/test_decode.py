from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
import bundle
import report


class Decode(unittest.TestCase):
    def test_sign_lanes(self):
        for byte in range(256):
            signs = byte ^ ((byte.bit_count() & 1) << 7)
            self.assertEqual(signs.bit_count()%2,0)
            for shift in (0,4):
                spread = ((signs >> shift)&15)*0x10204080
                for lane in range(4):
                    self.assertEqual((spread >> (8*lane+7)) & 1, (signs >> (shift+lane))&1)

    def test_fixture(self):
        with TemporaryDirectory() as d:
            out = Path(d)/'run'
            bundle.bundle(out)
            subprocess.run(['bash','-n',out/'run'],check=True)
            src = (out/'fixture.inc').read_text()
            self.assertIn('121041 : 121017',src)
            self.assertEqual(src.count('down121<'),len(bundle.MODES))
            self.assertIn('GGML_TYPE_IQ3_XXS,block_iq3_xxs',src)
            self.assertIn('mul_mat_vec_q_moe<type,2,false>',src)
            self.assertNotIn('iq3s_grid',bundle.tile())
            self.assertEqual(bundle.MODES,report.previous.MODES)
