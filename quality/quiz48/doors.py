"""A host selects a reveal order independently of the uniformly hidden prizes."""
from fractions import Fraction
from itertools import combinations
from random import Random


def question(seed=4812):
    a, g, d, e, f, c, b = Random(seed).sample("ABCDEFG", 7)
    orders = (g+d+e+f+c+b, g+e+f+b+d+c)
    text = (
        "Exactly two of seven doors A through G hide prizes. All 21 pairs are "
        f"equally likely. Door {a} stays closed. Independently of the prizes, "
        "the host flips a fair coin once. Heads gives the search order "
        f"{orders[0]} and tails gives {orders[1]}, each read left to right. "
        "The host knows the prize locations, skips prize doors and opens the "
        "first three empty doors in the selected order. You see only the opened "
        f"doors, in order {g}, {e}, {f}. You do not see the coin, skips or timing. "
        f"Given this observation, what is the probability that door {d} hides "
        "a prize? Reply only with a reduced fraction p/q."
    )
    # Enumerate equiprobable (coin, pair) outcomes.
    worlds = [pair for pair in combinations("ABCDEFG", 2) for order in orders
              if [door for door in order if door not in pair][:3] == [g, e, f]]
    brute = Fraction(sum(d in pair for pair in worlds), len(worlds))
    # Given the reveals, viable prize pairs lie among the other four doors.
    # Heads also requires D (the skipped second door), tails adds no condition.
    # The three pairs containing D work for both coins, the other three for one.
    weighted = Fraction(3 * 2, 3 * 2 + 3)
    if brute != weighted:
        raise ValueError("The probabilities disagree")
    return {"seed": seed, "prompt": text, "enumeration": str(brute), "weighted": str(weighted)}


if __name__ == "__main__":
    import json
    print(json.dumps(question(), indent=2))
