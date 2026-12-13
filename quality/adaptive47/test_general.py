"""Independent anchors for the integer questions. No generated answers needed."""
from itertools import combinations
import unittest

from quality.adaptive47.general import GENERAL, expected


class GeneralQuestions(unittest.TestCase):
    def test_public_questions(self):
        self.assertEqual([row["group"] for row in GENERAL], ["logic", "order", "quantity", "exact"] * 2)
        self.assertEqual(len({row["id"] for row in GENERAL}), 8)
        for row in GENERAL:
            with self.subTest(key=row["id"]):
                self.assertEqual(set(row), {"id", "group", "prompt"})
                self.assertIn("one integer in decimal digits only", row["prompt"])
                answer = expected(row["id"])
                self.assertIs(type(answer), int)
                self.assertNotIn(str(answer), row["prompt"])
        with self.assertRaises(KeyError):
            expected("missing")

    def test_deductions(self):
        # A blank 2 would require 1 and 6 starred but 1 and 7 blank.
        # With 2 starred, differing 1 and 6 would also require 4 and 7,
        # exceeding three stars. So both are blank, forcing 7 and then 5.
        self.assertEqual(expected("stars"), 257)
        # The books read C E B D A F from left to right.
        order = "CEBDAF"
        self.assertEqual(expected("shelf"), int("".join(str(order.index(x)+1) for x in "ABCDEF")))

    def test_timing(self):
        # Passenger counts per sailing give the sum of all departure times.
        departures = sum((6 + 12*i)*n for i, n in enumerate([6, 3, 7, 7, 5, 3]))
        arrivals = 6*5 + 8*5 + 17*2 + 18 + 19*6 + 31 + 42*4 + 43*3
        self.assertEqual(expected("ferry"), departures - arrivals)
        # To finish by 34, A through D must all finish glazing by 24.
        # They need all 24 minutes, forcing A then B. D must go next to
        # finish by 21, leaving C to finish at 24 and dry at 35.
        self.assertEqual(expected("glaze"), max(7+10, 13+18, 20+13, 24+11, 29+4))

    def test_quantities(self):
        # Enumerate individual marbles to condition on the observed draw.
        hits = mixed = 0
        for pair in combinations("RRRRRBBB", 2):
            for draw in combinations(tuple("RRBBBBB") + pair, 3):
                if draw.count("R") == 2:
                    hits += 1
                    mixed += pair[0] != pair[1]
        self.assertEqual((mixed, hits), (270, 591))
        self.assertEqual(expected("marbles"), 197)  # 270/591 reduces to 90/197.
        # Work back from 170 g in 21 L and 146 g in 19 L. The last pour
        # carried 170/3 g, the previous one 146 - 170/3 g.
        self.assertEqual(expected("dye"), (170*4 - (146*3 - 170)) // 2)

    def test_exact_constraints(self):
        # Rotate the unique short pair to 0 and 2 clockwise. The remaining
        # hooks can be (5,8), (5,10), (5,11), (6,10), (6,11) or (8,11).
        self.assertEqual(expected("lanterns"), 14 * 6)
        # Fix D, then use the width constraint to find A from B and C.
        # Best scores for D = 0 through 4, including the bonus.
        self.assertEqual(expected("mural"), max(154, 171, 172, 163, 150))
