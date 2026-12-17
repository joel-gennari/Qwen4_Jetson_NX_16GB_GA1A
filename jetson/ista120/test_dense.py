from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from jetson.ista120 import bundle, variant


class Dense(unittest.TestCase):
    def test_qualification(self):
        base = Path(__file__).resolve().parents[2]
        r = base/'results/2026-12-17'/('lab-'+variant.NAME[-3:])/'probe'
        self.assertEqual(sha256((r/'probe.txt').read_bytes()).hexdigest(),variant.TIMINGS)
        with TemporaryDirectory() as d:
            out = Path(d)/'run'
            bundle.build(out)
            subprocess.run(['bash','-n',out/'run'],check=True)
            self.assertEqual((out/'run').read_text().count('\narm '), 6)
            self.assertEqual((out/'run').read_text().count('\nowner_idle\n'), 2)
            for p in out.glob('*.py'):
                compile(p.read_text(), p.name, 'exec')
            self.assertIn(repr(variant.MARKERS[1]),(out/'trial.py').read_text())

    def test_guard(self):
        src = '#include "dense106.cuh"\n    const mmvq_parameter_table_id table_id  = get_device_table_id(cc);'
        generated = variant.dispatch(src)
        self.assertEqual(generated.count('<<<dim3('), 3)
        for k, rows in variant.SHAPES:
            self.assertIn(f'IQ4_XS_{k}_{rows} mode=', generated)
            self.assertIn(f'stride_row_x == {k//256} && stride_col_y == {k//32} && stride_col_dst == {rows}', generated)
        for key in ('cc == 870','warp_size == 32','!ids','!fusion.gate','!fusion.shared_up',
                    'ncols_dst == 5','nsamples_dst == 1','nchannels_dst == 1','& 7u','& 3u'):
            self.assertIn(key,generated)
        with self.assertRaises(ValueError):
            variant.dispatch(generated)
