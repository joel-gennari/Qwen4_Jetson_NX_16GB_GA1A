from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


def qualify(test, trial, config, n):
    path = next(Path(__file__).resolve().parents[2].glob(f'results/*/lab-{n}/probe/probe.txt'))
    test.assertEqual(sha256(path.read_bytes()).hexdigest(),config.TIMINGS)
    with TemporaryDirectory() as d:
        out = Path(d)/'run'
        trial.build(out)
        subprocess.run(['bash','-n',out/'run'],check=True)
        test.assertEqual((out/'run').read_text().count('\narm '),6)
        test.assertEqual((out/'run').read_text().count('\nowner_idle\n'),2)
        for p in out.glob('*.py'):
            compile(p.read_text(),p.name,'exec')
        src = (out/'trial.py').read_text()
        for ids in (trial.GATES[1],config.DOWNS[1],trial.MARKERS[1]):
            test.assertIn(repr(ids),src)
        test.assertEqual(sha256((out/(config.NAME+'.cuh')).read_bytes()).hexdigest(),config.TILE)
        with test.assertRaises(ValueError):
            config.dispatch('different')


class Expert(unittest.TestCase):
    def test_probe(self):
        from jetson.ista123 import bundle, variant
        qualify(self,bundle,variant,121)
