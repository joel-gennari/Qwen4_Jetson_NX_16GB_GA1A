import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

from jetson.ista103 import bundle, variant
from jetson.ista99.link import checked


class Integration(unittest.TestCase):
    def test_launch(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/'lab'
            bundle.build(out)
            subprocess.run(['bash','-n',out/'run'], check=True)
            shell = (out/'run').read_text()
            self.assertEqual(shell.count('\narm '), 6)
            for key in ('flock -n 9','trap restore EXIT','start 9>&-',variant.RECEIPT):
                self.assertIn(key, shell)
            src = (out/'trial.py').read_text()
            self.assertIn("GPU = ROOT/'ista101/full'", src)
            self.assertIn("['IQ2_XS mode=5', 'IQ3_S mode=1']", src)
            compile(src,'trial.py','exec')
            checked(out/'gate102.cuh',variant.GATE)
            spec = importlib.util.spec_from_file_location('link103',out/'link.py')
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self.assertEqual(mod.BASE, Path(d).resolve()/'ista101/full')
            self.assertEqual(mod.PROBE, Path(d).resolve()/'ista102')
            self.assertIn('gate100.cuh',mod.HEADERS)
            with self.assertRaisesRegex(ValueError,'Unexpected CUDA'):
                mod.dispatch('changed')
