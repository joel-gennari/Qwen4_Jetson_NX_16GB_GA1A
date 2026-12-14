"""Cross-check the synthetic ring challenge without reading private data."""
import unittest

from ring import count_paths, enumerate_subsets, question


class TestRing(unittest.TestCase):
    def test_small_rings(self):
        for n in range(3, 10):
            values = tuple(range(1, n + 1))
            for count in range(n + 1):
                for total in range(sum(values) + 2):
                    self.assertEqual(
                        enumerate_subsets(values, count, total),
                        count_paths(values, count, total),
                        (values, count, total),
                    )

    def test_equal_scores_are_distinct(self):
        for solve in (count_paths, enumerate_subsets):
            self.assertEqual(solve((1,) * 6, 3, 3), 2)
            self.assertEqual(solve((1,) * 6, 2, 2), 9)
            self.assertEqual(solve((1, 5, 7, 2), 2, 3), 0)

    def test_frozen_count(self):
        self.assertEqual(question(4802, 20, 6, 32)["dynamic"], 312)
