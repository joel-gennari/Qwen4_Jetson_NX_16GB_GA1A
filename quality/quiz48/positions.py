"""Recover a short message from periodically spaced lowercase letters."""
from random import Random


def question(seed=4813, start=7, stride=11, length=176):
    rng = Random(seed)
    source = "".join(rng.choice("anemost") for _ in range(length))
    text = (
        "The following string contains only lowercase ASCII letters. "
        "Number its letters from 1 at the left. Read the letters at positions "
        f"{start}, {start + stride}, {start + 2 * stride} and so on, adding "
        f"{stride} each time until the next position exceeds the string length. "
        "Reply only with the selected letters concatenated in that order, "
        f"without spaces. The string is {source}"
    )
    sliced = source[start - 1::stride]
    extracted = []
    countdown = start
    for letter in source:
        countdown -= 1
        if countdown == 0:
            extracted.append(letter)
            countdown = stride
    scanned = "".join(extracted)
    if sliced != scanned:
        raise ValueError("The messages disagree")
    return {"seed": seed, "prompt": text, "slice": sliced, "scan": scanned}


if __name__ == "__main__":
    import json
    print(json.dumps(question(), indent=2))
