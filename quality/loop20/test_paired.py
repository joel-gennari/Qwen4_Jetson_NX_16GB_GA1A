"""Offline checks for the paired analysis."""

import unittest

from quality.loop20.paired import independent, paired


class PairedTests(unittest.TestCase):
    def test_binary_exact(self):
        result = paired([True] * 7 + [False] * 13, [False] * 7 + [True] * 13)
        self.assertEqual((result["better"], result["worse"]), (13, 7))
        self.assertEqual(result["p"], 0.263176)

    def test_ties(self):
        self.assertEqual(paired([1, 0], [1, 0])["p"], 1)

    def test_three_seeds_are_one_cluster(self):
        result = paired([0, 0, 2], [3, 3, 2], repeats=3)
        self.assertEqual(result["p"], 0.5)
        self.assertEqual(result["gain_pp"], 66.67)

    def test_invalid_rows(self):
        row = dict(suite="livecodebench_v6_full", question_id="a", arm="stock_t1",
                   passed=True, passed_raw=True, finish_reason="stop")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            independent([row, row])
        with self.assertRaisesRegex(ValueError, "stop-only"):
            independent([dict(row, finish_reason="length")])
        with self.assertRaisesRegex(ValueError, "matched"):
            independent([row])

    def test_mismatched_seeds(self):
        rows = [dict(suite="livecodebench_v6_full", question_id=str(i), arm=arm,
                     passed=True, passed_raw=True, finish_reason="stop", seed=i + offset)
                for i in range(175) for offset, arm in enumerate(("stock_t1", "looped_t3"))]
        with self.assertRaisesRegex(ValueError, "unmatched trial"):
            independent(rows)
