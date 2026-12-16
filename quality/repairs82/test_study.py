"""Offline checks of the measurement boundary, without live inference."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quality.repairs82.cases import BANK
from quality.repairs82.stalls import STALLS
from quality.repairs82.score import assess
from quality.repairs82.trial import prepare, check


class Study(unittest.TestCase):
    def test_inputs(self):
        for name in ("frozen","stalls","higher"):
            for row in Path(__file__).with_name(name+".sha256").read_text().splitlines():
                digest, path = row.split()
                self.assertEqual(digest,sha256(Path(path).read_bytes()).hexdigest())

    def test_banks(self):
        self.assertEqual(len(BANK),12)
        self.assertEqual(len(STALLS),8)
        self.assertFalse(set(BANK).intersection(STALLS))
        for name,(_,code,tests) in BANK.items():
            self.assertGreater(len(tests),4)
            self.assertEqual(check(name,{"answer.py":code})[0]["rule"],"example")

    def test_matched_repair(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            baseline = prepare(root/"off","coverage",0)
            enabled = prepare(root/"on","coverage",512)
            self.assertEqual(baseline,enabled)
            self.assertNotIn("[5, 9]",str(enabled))

    def test_delivery_and_regression_are_separate(self):
        name = "lone"
        previous = BANK[name][1]
        result = assess(name, "def lone(items):\n    return 3\n", previous)
        self.assertTrue(result["public_pass"])
        self.assertFalse(result["verified"])
        self.assertGreater(result["lost"],0)
        self.assertFalse(result["repeat"])
        for bad in ("", "def lone(", "from math import sin", previous):
            self.assertFalse(assess(name,bad,previous)["repeat"])
