"""Checks for the directed tour puzzle."""
import unittest

from tour import brute_force, held_karp, question


class TestTour(unittest.TestCase):
    def test_return_and_direction(self):
        for solve in (brute_force, held_karp):
            self.assertEqual(solve([[0, 4], [11, 0]]), 15)
            self.assertEqual(solve([[0, 1, 3], [2, 0, 9], [8, 7, 0]]), 12)

    def test_frozen_cost(self):
        self.assertEqual(question()["dynamic"], 236)
