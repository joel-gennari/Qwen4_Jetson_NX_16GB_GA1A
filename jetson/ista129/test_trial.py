from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from jetson.ista129 import bundle, link, report


class Four(unittest.TestCase):
    def test_previous_pins(self):
        root = report.BASE.parents[3]/'2026-12-16/lab-84'
        for file,digest in (('probe/probe.txt',link.PROBE),('probe/score.json',link.SCORE)):
            self.assertEqual(sha256((root/file).read_bytes()).hexdigest(),digest)
        self.assertTrue(json.loads((root/'probe/score.json').read_text())['eligible'])
        self.assertEqual(sha256((report.BASE/'qualification.txt').read_bytes()).hexdigest(),link.RECEIPT)
        self.assertIn(link.PACKED+'  packed.cuh',(root/'link/qualification.txt').read_text())
        self.assertEqual(link.dispatch(link.CONTROL),link.CANDIDATE)
        with self.assertRaises(ValueError):
            link.dispatch(link.CONTROL*2)

    def test_pair(self):
        with TemporaryDirectory() as d:
            out = Path(d)/'run'
            bundle.build(out)
            subprocess.run(['bash','-n',out/'run'],check=True)
            run = (out/'run').read_text()
            self.assertEqual(run.count('\nowner_idle\n'),2)
            self.assertIn('trap restore EXIT',run)
            self.assertEqual(run.count('\narm '),6)
            self.assertEqual(len(json.loads((out/'thinking.json').read_text())),6)
            for p in out.glob('*.py'):
                compile(p.read_text(),p.name,'exec')
            self.assertNotIn('.private',(out/'client.py').read_text())

    def test_bad_answer(self):
        rows = list(map(json.loads,(report.CONTROL/'1.jsonl').read_text().splitlines()[2:]))
        report.verify(rows,rows)
        for bad in (dict(accepted=1),dict(thought=False),dict(answer_sha256='changed')):
            with self.assertRaises(ValueError):
                report.verify([dict(rows[0],**bad)]+rows[1:],rows)
