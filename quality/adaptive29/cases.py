"""New synthetic repairs. Keep the two Round 25 example slots and caller protocol."""
from quality.direct25.cases import payload, prompt


def rewind(xs, k):
    """Count indices i where xs[i] occurred exactly once in the preceding k entries. Use all available entries at the start."""
    return sum(xs[max(0, i-k):i].count(x) == 1 for i, x in enumerate(xs))


def relay_cost(xs, k):
    """Return the sum of the smallest absolute value in each consecutive block of k entries. Include the final partial block."""
    return sum(min(map(abs, xs[i:i+k])) for i in range(0, len(xs), k))


def spokes(xs, k):
    """Count unordered pairs of distinct indices whose values have the same remainder modulo k but are unequal."""
    return sum(a != b and (a-b) % k == 0 for i, a in enumerate(xs) for b in xs[:i])


def border(xs, k):
    """Count lengths from 1 to k where a prefix equals the suffix of the same length. Do not allow the two pieces to overlap."""
    return sum(xs[:i] == xs[-i:] for i in range(1, min(k, len(xs)//2)+1))


def crossing(xs, k):
    """Count adjacent pairs where one entry is strictly below k and the other strictly above k, in either order."""
    return sum((x-k)*(y-k) < 0 for x, y in zip(xs, xs[1:]))


def stillness(xs, k):
    """Count overlapping windows of exactly k values where the largest and smallest differ by at most one."""
    return sum(max(xs[i:i+k])-min(xs[i:i+k]) <= 1 for i in range(len(xs)-k+1))


def shelf_life(xs, k):
    """Count distinct IDs occurring at least k times and having no adjacent equal copies of that ID."""
    return sum(xs.count(v) >= k and not any(a == b == v for a, b in zip(xs, xs[1:])) for v in set(xs))


def reset_cost(xs, k):
    """Count nonempty suffixes whose sum exceeds k and whose first value is strictly negative."""
    return sum(x < 0 and sum(xs[i:]) > k for i, x in enumerate(xs))


def openings(xs, k):
    """Count maximal runs of strictly positive entries whose sum is at least k."""
    count = 0
    subtotal = 0
    for x in xs + [0]:
        if x > 0:
            subtotal += x
        else:
            count += subtotal >= k
            subtotal = 0
    return count


def mirror_cost(xs, k):
    """From the ends moving inward, pair first with last, second with penultimate and so on. Sum absolute differences of the first k such pairs or all disjoint pairs if fewer."""
    return sum(abs(xs[i]-xs[-i-1]) for i in range(min(k, len(xs)//2)))


def fees(xs, k):
    """Charge k for the first occurrence of each distinct value. Each later occurrence costs its absolute value. Return the total cost."""
    return sum(k if v not in xs[:i] else abs(v) for i, v in enumerate(xs))


def ticket(xs, k):
    """Count indices with at least k strictly smaller entries to the right. Count duplicates separately when tallying smaller entries."""
    return sum(sum(y < x for y in xs[i+1:]) >= k for i, x in enumerate(xs))


BANK = {fn.__name__: fn for fn in (rewind, relay_cost, spokes, border, crossing, stillness,
                                    shelf_life, reset_cost, openings, mirror_cost, fees, ticket)}
EXTENDED = ('spokes', 'border', 'openings', 'mirror_cost')


def fresh():
    for name, fn in BANK.items():
        text = prompt(fn)
        if name in EXTENDED:
            # Extra caller context, independent of all grading inputs.
            samples = '\n'.join(f'    contrast({list(range(i-5, i+7))}, {i % 4 + 1}),' for i in range(12))
            demo = f'# examples.py (unchanged)\nfrom compare import contrast\nresults = [\n{samples}\n]\n\n'
            text = text.replace('Review found', demo + 'Review found')
        yield name, dict(payload(text, 0), max_tokens=128)
