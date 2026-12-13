"""Local-only independent checks. Never send these to the server."""
from itertools import product
import re

VALUES = {
    'aliases': [[[2, 5, 7], [2, 5]], [[2, 5, 7], [3, 2]], [2, 5, 7]],
    'ledger': [0, 14, 22, 8, 8, 8, 12, 4],
    'loops': [10, -1, 20, -2, 30, 50, 52],
    'schedule': [6, 15, 8, 11, 9, 16],
    'slices': [[0, 1, 7, 4, 1, 6, 0, 1, 7], [1, 0, 4, 0]],
    'rollover': [114, 87, 6],
}


def cases(name):
    if name == 'cap':
        for n in [*range(261), 999, 2**54+1]:
            yield [n], 3*sum(n > k for k in range(45, 225, 20))
        return
    if name == 'escape':
        for k in range(7):
            for chars in product('a|\\', repeat=k):
                text = ''.join(chars)
                fields = ['']
                for token in re.findall(r'\\.|.', text):
                    if token == '|':
                        fields.append('')
                    else:
                        fields[-1] += token[-1]
                yield [text], fields
        return
    if name == 'gaps':
        for k in range(6):
            for xs in product((-5, -3, 0, 1, 4), repeat=k):
                missing = sorted(set(range(min(xs, default=0), max(xs, default=0))) - set(xs))
                result = []
                for x in missing:
                    if result and result[-1][-1] == x-1:
                        result[-1][-1] = x
                    else:
                        result.append([x, x])
                yield [list(xs)], result
        yield [[2000, -8, 1998]], [[-7, 1997], [1999, 1999]]
        return
    for k in range(7):
        for xs in product((-2, 0, 1, 3), repeat=k):
            if name == 'islands':
                signs = ''.join('+' if x > 0 else '-' if x < 0 else '0' for x in xs)
                value = [m.count('+') for m in re.findall(r'\+(?:0?\+)*', signs)]
            elif name == 'pivot':
                costs = [(abs(sum(xs[:i])-sum(xs[i+1:])), -i) for i in range(k)]
                value = -min(costs)[1] if k else -1
            elif name == 'queue':
                value = [x for i,x in enumerate(xs) if x not in xs[i+1:]]
            else:
                raise ValueError(name)
            yield [list(xs)], value
