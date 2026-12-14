"""Check a directed minimum-cost tour by exhaustive search and subset DP."""
from itertools import permutations
from random import Random


def brute_force(cost):
    def price(order):
        route = (0,) + order + (0,)
        return sum(cost[a][b] for a, b in zip(route, route[1:]))

    return min(price(order) for order in permutations(range(1, len(cost))))


def held_karp(cost):
    n = len(cost)
    # Start in town zero and extend each path to one unvisited town.
    layer = {(1, 0): 0}
    for _ in range(n - 1):
        following = {}
        for (seen, last), value in layer.items():
            for town in range(1, n):
                if not seen & (1 << town):
                    key = seen | (1 << town), town
                    candidate = value + cost[last][town]
                    if key not in following or following[key] > candidate:
                        following[key] = candidate
        layer = following
    return min(value + cost[last][0] for (_, last), value in layer.items())


def question(seed=4811):
    rng = Random(seed)
    towns = "ABCDEFGHIJ"
    cost = [[0 if a == b else rng.randint(10, 79) for b in towns] for a in towns]
    rows = "\n".join(a + " " + " ".join(map(str, row)) for a, row in zip(towns, cost))
    text = (
        "Ten towns A through J are linked by direct buses. Start at A, visit each "
        "of B through J exactly once in any order, then return to A. Use exactly "
        "ten direct rides. Fares may differ by direction. Each row gives the fares "
        "from the named town to destinations A B C D E F G H I J in that order.\n"
        + rows +
        "\nWhat is the minimum total fare? Reply only with the integer in decimal digits."
    )
    exhaustive = brute_force(cost)
    optimum = held_karp(cost)
    if exhaustive != optimum:
        raise ValueError("The two fares disagree")
    return {"seed": seed, "prompt": text, "enumeration": exhaustive, "dynamic": optimum}


if __name__ == "__main__":
    import json
    print(json.dumps(question(), indent=2))
