from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from jetson.ista97.report import Kernel
from jetson.ista125.report import timeline
from jetson.ista125 import bundle


class Trace(unittest.TestCase):
    def test_intervals(self):
        kernels, copies = [], []
        for t in range(0,1100,100):
            kernels.append(Kernel(t,t+10,'top_k_radix_init','',1,1,1,1,1,1))
            kernels.append(Kernel(t+10,t+20,'mul_mat_q_few','',15520,1,1,1,1,1))
            copies.extend([(t+20,t+30,2,40960),(t+50,t+60,1,40960)])
        result = timeline(kernels,copies)
        self.assertEqual(result['intervals'],10)
        self.assertEqual(result['missing']['dense106'],800)
        self.assertEqual(result['gaps']['readback 40 KiB → upload 40 KiB']['count'],10)
        self.assertEqual(result['overlap_ms'],0)
        self.assertEqual(result['unrecorded_ms'],.00006)
        with self.assertRaises(ValueError):
            timeline(kernels[2:],copies)
        calls = [(t+25,t+40) for t in range(0,1000,100)]
        result = timeline(kernels,copies,calls)
        self.assertEqual(result['host_gap_breakdown']['readback 40 KiB → upload 40 KiB'],
                         dict(inside_runtime_ms=.00001, outside_runtime_ms=.00001))
        with self.assertRaisesRegex(ValueError,'Overlapping'):
            timeline(kernels,copies,[(1,3),(2,5)])

    def test_dense_groups(self):
        kernels = []
        for t in range(0,11000,1000):
            kernels.append(Kernel(t,t+10,'top_k_radix_init','',1,1,1,1,1,1))
            kernels.append(Kernel(t+10,t+20,'mul_mat_q_few','',15520,1,1,1,1,1))
            for i,kind in enumerate((8,13)):
                k = t+20+i*100
                kernels.append(Kernel(k,k+100,'mul_mat_q_few',f'void mul_mat_q_few<(ggml_type){kind},',
                                      128,1,1,32,4,1))
        result = timeline(kernels,[])
        self.assertEqual(result['dense_groups'], {'Q8_0 grid X 128':dict(calls=10,ms=.0001),
                                                  'Q5_K grid X 128':dict(calls=10,ms=.0001)})
        kernels[2] = kernels[2]._replace(by=8)
        with self.assertRaisesRegex(ValueError,'Unexpected dense'):
            timeline(kernels,[])

    def test_isolation(self):
        with TemporaryDirectory() as d:
            out=Path(d)/'profile'
            bundle.build(out)
            run=(out/'run').read_text()
            subprocess.run(['bash','-n',out/'run'],check=True)
            self.assertEqual(run.count('\narm '),1)
            self.assertEqual(run.count('\nowner_idle\n'),2)
            self.assertNotIn('link.py',run)
            self.assertIn('control_check',run)
            self.assertIn('trap restore EXIT',run)
            for p in out.glob('*.py'):
                compile(p.read_text(),p.name,'exec')
