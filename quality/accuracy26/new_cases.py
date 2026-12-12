"""Six synthetic one-line repairs using the Round 25 prompt and case generator."""
import json

from quality.accuracy26.prepare import requests
from quality.direct25.cases import payload, prompt


def rent(xs, k):
    """An item costs its value minus k, floored at zero. Buy the cheapest item of each consecutive pair. Ignore the odd tail. Return total cost."""
    return sum(max(0, min(a, b)-k) for a, b in zip(xs[::2], xs[1::2]))


def calm(xs, k):
    """Count nonempty contiguous slices with maximum minus minimum strictly below k."""
    return sum(max(xs[i:j])-min(xs[i:j]) < k for i in range(len(xs)) for j in range(i+1, len(xs)+1))


def runner_up(xs, k):
    """For each consecutive window of k entries, take the second largest distinct value, or zero if absent. Sum the results."""
    levels = (sorted(set(xs[i:i+k])) for i in range(len(xs)-k+1))
    return sum(v[-2] for v in levels if len(v) > 1)


def ping(xs, k):
    """Count indices with a strictly smaller entry both among the previous k positions and among the next k positions."""
    return sum(any(v < x for v in xs[max(0, i-k):i]) and any(v < x for v in xs[i+1:i+1+k])
               for i, x in enumerate(xs))


def latches(xs, k):
    """Count distinct IDs occurring at least k times with both first and last occurrences at even zero-based indices."""
    return sum(xs.count(x) >= k and xs.index(x) % 2 == 0 and (len(xs)-1-xs[::-1].index(x)) % 2 == 0
               for x in set(xs))


def excess(xs, k):
    """For each entry take its positive excess over the sum of up to k preceding entries, using zero if none precede it. Sum these excesses."""
    return sum(max(0, x-sum(xs[max(0, i-k):i])) for i, x in enumerate(xs))


NEW = {f.__name__: f for f in (rent, calm, runner_up, ping, latches, excess)}


def jobs():
    return requests() + [(name, dict(payload(prompt(fn), 0), max_tokens=128)) for name, fn in NEW.items()]


if __name__ == '__main__':
    print(json.dumps(jobs()))
