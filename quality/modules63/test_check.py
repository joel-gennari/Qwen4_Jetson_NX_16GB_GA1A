"""Repeat the offline command and API checks without requiring an installed Cline."""
import json
from pathlib import Path
import unittest

from quality.modules63.check import check


class ModuleTrial(unittest.TestCase):
    def test_reviewed_steps(self):
        evidence = Path(__file__).resolve().parents[2]/'results/2026-12-15/lab-63/summary.json'
        expected = json.loads(evidence.read_text())
        self.assertEqual(expected['cline_handoffs'], 2)
        self.assertEqual(check(), dict(expected, cline_handoffs=0))
