from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from jetson.ista116 import bundle, variant


class Integration(unittest.TestCase):
    def test_launch(self):
        with TemporaryDirectory() as d:
            out = Path(d)/'lab'
            bundle.build(out)
            subprocess.run(['bash','-n',out/'run'],check=True)
            shell = (out/'run').read_text()
            self.assertEqual(shell.count('\narm '), 6)
            self.assertEqual(shell.count('\nowner_idle\n'), 2)
            for key in ('flock -n 9','trap restore EXIT','start 9>&-',variant.RECEIPT):
                self.assertIn(key, shell)
            for p in out.glob('*.py'):
                compile(p.read_text(),p.name,'exec')
            self.assertIn("Q8_0 mode=9",(out/'trial.py').read_text())
            self.assertIn("if tile != header:", (out/'link.py').read_text())
            self.assertEqual(sha256((out/'dense106.cuh').read_bytes()).hexdigest(),variant.TILE)
            r = bundle.HERE.parents[1]/'results/2026-12-17/lab-106/probe'
            self.assertEqual(sha256((r/'probe.txt').read_bytes()).hexdigest(),variant.TIMINGS)
            data = json.loads((r/'summary.json').read_text())
            self.assertEqual((data['mode'],tuple(data['settings'])),(variant.MODE,variant.SPEC))

    def test_dispatch(self):
        src = '#include "gate105.cuh"\n    const mmvq_parameter_table_id table_id  = get_device_table_id(cc);'
        new = variant.dispatch(src)
        for key in ('cc == 870', 'warp_size == 32', '!ids', '!fusion.gate', '!fusion.shared_up',
                    'ncols_x == 256', 'nrows_x == 8192', 'ncols_dst == 5', 'stride_row_x == 8',
                    'stride_col_y == 16', 'stride_col_dst == 8192', 'nsamples_dst == 1',
                    'nchannels_dst == 1', '& 3u', 'dense106<4,4,4,1,0><<<dim3(512,1,1)'):
            self.assertIn(key, new)
        with self.assertRaises(ValueError):
            variant.dispatch(new)
