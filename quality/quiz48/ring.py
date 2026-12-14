"""Generate a synthetic counting question and cross-check it in two ways."""
from functools import lru_cache
from itertools import combinations
from random import Random


def enumerate_subsets(weights, count, target):
    """Check every subset of the requested size using circular successor tests."""
    n = len(weights)
    return sum(
        sum(weights[i] for i in indices) == target
        and all((i + 1) % n not in indices for i in indices)
        for indices in combinations(range(n), count)
    )


def count_paths(weights, count, target):
    """Split on the first position, then count independent sets on a path."""
    @lru_cache(None)
    def paths(values, remaining, total):
        if remaining == 0:
            return int(total == 0)
        if remaining < 0 or len(values) < 2 * remaining - 1:
            return 0
        skip_last = paths(values[:-1], remaining, total)
        take_last = paths(values[:-2], remaining - 1, total - values[-1])
        return skip_last + take_last

    return (paths(weights[1:], count, target)
            + paths(weights[2:-1], count - 1, target - weights[0]))


def question(seed=4801, n=18, count=6, target=31):
    rng = Random(seed)
    weights = tuple(rng.randint(1, 9) for _ in range(n))
    text = (
        f"A circular display has {n} lamps numbered 1 through {n} in clockwise order. "
        f"Their scores in that order are {', '.join(map(str, weights))}. "
        f"Choose exactly {count} distinct lamps. No two chosen lamps may be neighbors "
        f"on the circle, so lamps {n} and 1 cannot both be chosen. "
        f"How many sets of chosen lamp numbers have scores summing to exactly {target}? "
        "Each set counts once, regardless of selection order. Different sets of "
        "lamp numbers count separately even if their scores match. "
        "Reply with just the integer in decimal digits."
    )
    brute = enumerate_subsets(weights, count, target)
    dynamic = count_paths(weights, count, target)
    if brute != dynamic:
        raise ValueError("The two counts disagree")
    return {"seed": seed, "prompt": text, "enumeration": brute, "dynamic": dynamic}


if __name__ == "__main__":
    import json
    print(json.dumps(question(), indent=2))
