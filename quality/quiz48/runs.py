"""Compare counting letter runs directly with their seeded lengths."""
from itertools import groupby
from random import Random


def question(seed=4814):
    rng = Random(seed)
    runs = [rng.randint(37, 139) for _ in range(13)]
    prompt = (
        "This string contains runs of lowercase ASCII a and b. "
        "Give the length of every run of a, in order from left to right. "
        "A run is a maximal contiguous group of identical letters. Reply "
        "only with the lengths separated by commas. The string is "
        + "".join("ab"[i % 2] * length for i, length in enumerate(runs))
    )
    direct = ",".join(map(str, runs[::2]))
    scan = ",".join(str(len(list(g))) for c, g in groupby(prompt.split()[-1]) if c == "a")
    if direct != scan:
        raise ValueError("The lengths disagree")
    return {"seed": seed, "prompt": prompt, "generated": direct, "scan": scan}
