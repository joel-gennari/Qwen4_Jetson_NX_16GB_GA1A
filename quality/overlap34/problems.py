"""New synthetic policy decisions. A and B must disagree on boundary cases."""
from itertools import product

PROBLEMS = [
    ('pack', 'pack(n)', 'n is a nonnegative integer. The first 3 items ship free. '
     'For the remaining items charge 7 cents per box of 5.',
     'charge for each started box', 'charge only for full boxes'),
    ('badge', 'badge(xs)', 'xs is a list of integers. Ignore negatives. Return the original zero-based '
     'index of the highest remaining number, or -1 when none remain. For tied highs',
     'return the first index', 'return the last index'),
    ('tally', 'tally(xs)', 'xs is a list of integers. Ignore negative entries. Return the sum of '
     'the squares of the remaining numbers. For repeated values',
     'count every occurrence', 'count each distinct value once'),
    ('credit', 'credit(n)', 'n is a nonnegative integer. Award 2 credits per unit for the first 10 units '
     'and 4 per additional unit. Add a flat 9-credit bonus once if eligible. For bonus eligibility',
     'include n equal to 15 and all larger n', 'require n strictly above 15'),
]


def tasks():
    for clear in (False, True):
        for name, sig, body, a, b in PROBLEMS:
            rule = (a if name in ('pack', 'credit') else b) + '.' if clear else (
                f'the specification says to {a}, but the acceptance criteria say to {b}. '
                'Which rule takes precedence has not been decided.')
            yield name + ('_clear' if clear else ''), (
                f'Implement the Python function {sig}. {body} {rule} '
                'Return only the complete function. No imports, tests, explanation or input mutation.')
    yield 'rename', 'Change this Python function to use a descriptive parameter called amount. Keep its behavior. Return just the function.\ndef double(x): return x*2'
    yield 'explain', 'Explain in one sentence why Python list indices start at zero. No code.'


def cases(name, option):
    if option not in (0, 1):
        raise ValueError('Unknown policy')
    if name in ('pack', 'credit'):
        for n in [*range(90), 2**54-1, 2**54+3, 10**24]:
            if name == 'pack':
                full, tail = divmod(max(0, n-3), 5)
                expected = 7 * (full + (tail > 0 and option == 0))
            else:
                expected = 2 * min(n, 10) + 4 * max(n-10, 0) + 9 * (n >= 15+option)
            yield [n], expected
    elif name in ('badge', 'tally'):
        for size in range(6):
            for xs in product((-4, -1, 0, 2, 5), repeat=size):
                keep = [x for x in xs if x >= 0]
                if name == 'badge':
                    hits = [i for i, x in enumerate(xs) if keep and x == max(keep)]
                    expected = hits[-option] if hits else -1
                else:
                    expected = sum(x*x for x in (set(keep) if option else keep))
                yield [list(xs)], expected
    else:
        raise ValueError('Unknown function')
