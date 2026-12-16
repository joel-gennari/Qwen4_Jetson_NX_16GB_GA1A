import json
from pathlib import Path
import shutil
import tempfile
import unittest

from jetson.speed84 import bundle, report


class Trial(unittest.TestCase):
    def test_bundle(self):
        with tempfile.TemporaryDirectory() as root:
            dst = Path(root)/'schedule'
            with self.assertRaises(ValueError):
                bundle.build(dst, '../bad', 'a'*64)
            bundle.build(dst, 'group84_sample', 'a'*64)
            data = json.loads((dst/'tasks.json').read_text())
            self.assertEqual([len(g) for g in data['jobs']], [13,15,4])
            self.assertEqual([g[-1]['task'][0] for g in data['jobs']], [f[0] for f in bundle.FRESH])
            self.assertIn('dot-experiment/group84_sample/full/candidate.so',
                          (dst/'runtime.sha256').read_text())
            with self.assertRaises(FileExistsError):
                bundle.build(dst, 'group84_sample', 'a'*64)

    def test_evidence(self):
        evidence = Path(__file__).resolve().parents[2]/'results/2026-12-16/lab-84/comparison'
        self.assertEqual(report.evaluate(evidence), json.loads((evidence/'summary.json').read_text()))
        with tempfile.TemporaryDirectory() as root:
            copy = Path(root)/'fixture'
            shutil.copytree(evidence, copy)
            caller = copy/'1.caller.json'
            row = json.loads(caller.read_text())
            row['candidate_dispatch'] = False
            caller.write_text(json.dumps(row))
            with self.assertRaisesRegex(ValueError, 'dispatch'):
                report.evaluate(copy)
