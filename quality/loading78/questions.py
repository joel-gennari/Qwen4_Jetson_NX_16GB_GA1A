"""Independent development prompts. Answers and operation labels stay on the grader."""
from fractions import Fraction
from itertools import combinations, permutations
import re


def examples():
    yield 'calc', 'Calculate (534 - 39) * 12 / 18 as a reduced fraction or integer.', '330'
    yield 'calc', 'Compute the exact decimal value of 12.75 times 6 plus 3.125.', '79.625'
    for text, start, step in [('apt42kkT932agsb2hq', 3, 4), ('Aw2z8oPSxCY32a', 2, 5)]:
        yield ('stride', f'From "{text}" start at position {start} (one-based) and take '
               f'every {step}th character until the end. Concatenate the selected characters.',
               ''.join(c for i, c in enumerate(text, 1) if i >= start and (i-start) % step == 0))
    for text, c in [('nnqnnnnqnqnnqqn', 'n'), ('X55q55555Y5Rq55', '5')]:
        yield ('runs', f'Give the lengths of maximal consecutive runs of {c} in "{text}", '
               'separated by commas with no spaces.', ','.join(str(len(m)) for m in re.findall(c+'+', text)))
    for values, target in [([1,2,3,4,5,4,3,2], 8), ([3,4,6,1,0,5,7,1,4], 11)]:
        result = sum(b-a > 1 and c-b > 1 and values[a]+values[b]+values[c] == target
                     for a,b,c in combinations(range(len(values)), 3))
        yield ('subsets', f'How many unordered subsets of exactly three nonadjacent positions in '
               f'this line of numbers sum to {target}? The ends are not adjacent.\n'
               + ', '.join(map(str, values)), str(result))
    for rows in [((0,4,8,7), (5,0,9,6), (3,2,0,1), (7,6,4,0)),
                 ((0,3,1,8), (2,0,4,9), (6,7,0,4), (1,4,2,0))]:
        cost = min(sum(rows[i][j] for i,j in zip((0,)+p, p+(0,))) for p in permutations((1,2,3)))
        yield ('tour', 'Find the minimum tour cost visiting each vertex once and returning to the '
               'start. Directed cost matrix, row to column.\n'
               + '\n'.join(' '.join(map(str, row)) for row in rows), str(cost))
    for items, seen, query in [('JKLMN', 'JK', 'N'), ('PQRSTU', 'PQ', 'R')]:
        yield ('observe', f'Exactly one of {items} is hidden uniformly at random. Scan in order '
               f'{items} skipping hidden items. The first two visible items are {seen}. '
               f'What is the probability that {query} is hidden? Return a reduced fraction.',
               str(Fraction(1, len(items)-2)))
