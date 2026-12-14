"""Second synthetic screen. Expected values computed independently on the scoring host."""
from fractions import Fraction
from itertools import combinations, permutations, groupby
from random import Random


def tasks():
    rng = Random(5102)
    items = []
    for i in range(2):
        start, step = [(4, 9), (2, 6)][i]
        token = ''.join(rng.choice('frostdale') for _ in range(74 + i*23))
        items.append((f'sample{i}', f'From this string extract the characters at positions {start}, '
                      f'{start+step}, {start+step*2} and so on at the same interval. Count from 1. '
                      f'Return just the letters joined in order. String: {token}',
                      ''.join(c for j,c in enumerate(token,1) if j >= start and (j-start)%step == 0)))
        token = ''.join(c*rng.randrange(2,26) for c in ['xyxyxyxyx','yyxyxyxy'][i])
        char = 'xy'[i]
        items.append((f'groups{i}', f'Give the lengths of all runs of the letter {char} in the '
                      f'following string in their original order. Return just comma-separated counts. {token}',
                      ','.join(str(len(list(g))) for c,g in groupby(token) if c==char)))
        n = 11+i
        values = [rng.randint(1,7) for _ in range(n)]
        layout = 'circle' if i else 'straight line'
        ways = sum(sum(values[k] for k in chosen) == 15 and
                   all(y-x>1 for x,y in zip(chosen,chosen[1:])) and
                   not (i and 0 in chosen and n-1 in chosen)
                   for chosen in combinations(range(n),4))
        items.append((f'count{i}', f'{n} stones form a {layout}. Their weights in order are '
                      + ', '.join(map(str, values)) + '. How many distinct subsets of four positions '
                      'total 15 with no adjacent stones chosen? Reply with digits only.', str(ways)))
        labels = 'PQRSUVX'[:6+i]
        matrix = [[rng.randrange(3,40) if a!=b else 0 for a in labels] for b in labels]
        rows = '\n'.join(label+' '+' '.join(map(str,row)) for label,row in zip(labels,matrix))
        cost = min(sum(matrix[a][b] for a,b in zip((0,)+p,p+(0,)))
                   for p in permutations(range(1,len(labels))))
        items.append((f'cycle{i}', f'What is the minimum cost to visit each depot exactly once '
                      f'and return to P, starting at P? Columns are in order {labels}. '
                      'Rows contain directed costs from the named origin. Give just the integer.\n'+rows, str(cost)))
        labels = 'ABCFHJ'
        orders = ['ABCHJF','FBAHCJ'] if not i else ['HCABJF','BACFJH','CFAJBH']
        event = 'AB' if not i else 'CA'
        query = 'F' if not i else 'H'
        outcomes = [pair for order in orders for pair in combinations(labels,2)
                    if ''.join(c for c in order if c not in pair)[:2] == event]
        odds = Fraction(sum(query in pair for pair in outcomes), len(outcomes))
        items.append((f'odds{i}', 'Two of the six labels ABCFHJ are hidden uniformly at random. '
                      'A reader independently chooses one of these orders uniformly: '+', '.join(orders)
                      + f'. It skips hidden labels. If its first two visible labels are {event} in that order, '
                      f'what is the conditional probability that {query} is hidden? Return just a reduced fraction.',
                      f'{odds.numerator}/{odds.denominator}'))
        total = Fraction(13+2*i, 1)*Fraction(5, 6) - Fraction(7, 11+i)
        items.append((f'fraction{i}', f'A baker takes {13+2*i} portions of 5/6 kg each and sets '
                      f'aside 7/{11+i} kg from the total. How many kg remain? Give only a reduced fraction.',
                      str(total)))
    return items
