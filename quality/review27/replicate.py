"""Unseen tasks with the same prompt shape, examples and caller protocol as Round 25."""
import json
from pathlib import Path
import sys

from quality.direct25.cases import payload, prompt
from quality.direct25.prepare import read
from quality.review27.prepare import digest, request


def skyline(xs, k):
    """Count values at least k above every earlier value. Always count the first entry if present."""
    return sum(i == 0 or x >= max(xs[:i])+k for i, x in enumerate(xs))


def anchors(xs, k):
    """Count distinct values whose first and last indices are at least k apart."""
    return sum(x in xs[i+k:] for i, x in enumerate(xs) if x not in xs[:i])


def invoices(xs, k):
    """Each entry adds its value to a balance starting at zero. Count nonempty prefixes with balance outside the inclusive interval [-k, k]."""
    return sum(abs(sum(xs[:j])) > k for j in range(1, len(xs)+1))


def local_min(xs, k):
    """Count positions strictly smaller than all other entries within k positions on either side. Include endpoints."""
    return sum(all(x < y for y in xs[max(0, i-k):i]+xs[i+1:i+1+k]) for i, x in enumerate(xs))


def renewals(xs, k):
    """Count values whose current occurrence number is a multiple of k. Count every such occurrence."""
    return sum(xs.count(x)//k for x in set(xs))


def busy_days(xs, k):
    """Count overlapping windows of exactly k entries with positive sum and no zero."""
    return sum(sum(xs[i:i+k]) > 0 and 0 not in xs[i:i+k] for i in range(len(xs)-k+1))


def split_cost(xs, k):
    """Return the minimum absolute sum of the remaining entries after deleting exactly k consecutive entries. Return zero if impossible."""
    return min((abs(sum(xs[:i]+xs[i+k:])) for i in range(len(xs)-k+1)), default=0)


def drift_fee(xs, k):
    """Sum excess absolute change over k for every adjacent pair. Changes of k or less cost zero."""
    return sum(max(0, abs(a-b)-k) for a, b in zip(xs, xs[1:]))


def bouquets(xs, k):
    """Return the largest sum of k distinct positive values from the list. Return zero if fewer than k exist."""
    options = sorted({x for x in xs if x > 0})
    return sum(options[-k:]) if len(options) >= k else 0


def settled(xs, k):
    """Count nonempty prefixes in which the most frequent value occurs exactly k times. Count each prefix at most once."""
    return sum(max(xs[:j].count(x) for x in xs[:j]) == k for j in range(1, len(xs)+1))


def reversal(xs, k):
    """Count overlapping windows of exactly k entries which are palindromes and contain at least two distinct values."""
    return sum(xs[i:i+k] == xs[i:i+k][::-1] and len(set(xs[i:i+k])) > 1 for i in range(len(xs)-k+1))


def jump_back(xs, k):
    """Count indices i where some earlier value strictly exceeds xs[i] and is at least k positions before i."""
    return sum(max(xs[:i-k+1]) > xs[i] for i in range(k, len(xs)))


FRESH = {f.__name__: f for f in (skyline, anchors, invoices, local_min, renewals, busy_days,
                                  split_cost, drift_fee, bouquets, settled, reversal, jump_back)}


def initial():
    return [[name, 0, dict(payload(prompt(fn), 0), max_tokens=128)] for name, fn in FRESH.items()]


def reviews(root, budget):
    result = []
    for (name, _, data), row, answer in zip(initial(), read(root/'rows.jsonl'),
                                             read(root/'answers.private'), strict=True):
        problem = data['messages'][0]['content']
        if ((name, digest(problem), digest(answer)) !=
                (row['name'], row['prompt_sha256'], row['answer_sha256'])):
            raise ValueError('Changed original')
        result.append(request(name, 0, problem, answer, budget))
    return result


if __name__ == '__main__':
    print(json.dumps(initial() if len(sys.argv) == 1 else reviews(Path(sys.argv[1]), int(sys.argv[2]))))
