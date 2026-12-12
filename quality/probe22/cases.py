"""Synthetic two-file bugs. The first four inputs are public, the rest stay local."""
from itertools import groupby
from random import Random


def runs(xs):
    return [(v, len(list(g))) for v, g in groupby(xs)]


def streak(xs):
    return max([0]+[j-i for i in range(len(xs)) for j in range(i+1,len(xs)+1)
                    if all(xs[k] < xs[k+1] for k in range(i,j-1))])


def peak(xs):
    return max(sum(xs[:i]) for i in range(len(xs)+1))


def gaps(xs):
    return sum(max(0, b-a-1) for a,b in zip(xs,xs[1:]))


def plateaus(xs):
    r = runs(xs)
    return sum(a[0]<b[0]>c[0] for a,b,c in zip(r,r[1:],r[2:]))


def changes(xs):
    nz = [x for x in xs if x]
    return sum(a*b<0 for a,b in zip(nz,nz[1:]))


def damp(xs):
    return max([0]+[sum(xs[i:j]) for i in range(len(xs)) for j in range(i+1,len(xs)+1)
                    if all(x>=0 for x in xs[i:j])])


def distance(xs):
    return max([0]+[j-i for i,x in enumerate(xs) for j,y in enumerate(xs) if x==y])


def repeat(xs):
    return sum(n//2 for _,n in runs(xs))


def drawdown(xs):
    return max([0]+[a-b for i,a in enumerate(xs) for b in xs[i:]])


def wait(xs):
    return sum(next((j for j in range(i+1,len(xs)) if xs[j]>x),len(xs))-i
               for i,x in enumerate(xs))


def occupied(xs):
    return len({i for x in xs for i in range(x,x+3)})


def bounce(xs):
    return sum((b-a)*(c-b)<0 for a,b,c in zip(xs,xs[1:],xs[2:]))


# Independently chosen arithmetic policies. Both public screens see the same caller checks.
RULES = [
    (streak, 'Length in elements of the longest strictly increasing contiguous run. Empty gives zero.',
     'slots', 'Fewest rows to seat n people. The first row seats four. Each row after the first contributes three usable seats. Zero people need zero rows.',
     lambda n: next(i for i in range(n+1) if n<=3*i+int(i>0))),
    (peak, 'Largest prefix sum including the empty prefix.',
     'pages', 'Return pages for n bytes, five bytes per page. Reserve a two-byte header on the first page even for an empty body.',
     lambda n: (n+6)//5),
    (gaps, 'Sum the number of integers strictly between each consecutive pair on rises only.',
     'bundles', 'Fewest packs of size 3 or 5 totaling exactly n. Impossible gives -1. Zero needs zero packs.',
     lambda n: min([i+j for i in range(n+1) for j in range(n+1) if 3*i+5*j==n],default=-1)),
    (plateaus, 'Count maximal equal runs strictly higher than both adjacent readings. Exclude endpoints.',
     'bonus', 'Count multiples of four from 0 to n inclusive excluding multiples of twelve, including zero among exclusions.',
     lambda n: n//4-n//12),
    (changes, 'Count sign changes after skipping all zero readings.',
     'penalty', 'Sum the marginal cost of n events. First two free. Subsequent events cost three each except every fifth event overall is free.',
     lambda n: sum(3 for i in range(3,n+1) if i%5)),
    (damp, 'Maximum sum of a contiguous block containing only nonnegative readings. Empty allowed.',
     'clusters', 'Smallest nonnegative k with k times (k-1) at least n.',
     lambda n: next(i for i in range(n+2) if i*(i-1)>=n)),
    (distance, 'Largest index difference between equal readings. No pair gives zero.',
     'tiles', 'Count full triangles of size 1, then 2, then 3 etc that fit sequentially in n tiles. Triangle k consumes k*(k+1)//2.',
     lambda n: max(i for i in range(n+1) if i*(i+1)*(i+2)<=6*n)),
    (repeat, 'Maximum count of disjoint equal adjacent pairs. Do not remove values or close gaps.',
     'hours', 'Count positive odd numbers strictly below n which are not divisible by three.',
     lambda n: sum(i%3!=0 for i in range(1,n,2))),
    (drawdown, 'Largest drop from any reading to a later reading. Zero if none.',
     'bands', 'Count powers of two strictly less than n, starting with one.',
     lambda n: sum(2**i<n for i in range(n))),
    (wait, 'For each index count steps to the first strictly greater reading to its right or to one past the end if absent. Return the sum.',
     'credits', 'Total freebies for n paid items. Every third item earns a freebie. Freebies count toward further groups of three. Carry leftover items forward.',
     lambda n: max(0,(n-1)//2)),
    (occupied, 'Total distinct integer positions covered by inclusive intervals [x,x+2] for all readings x.',
     'spares', 'Minimum extra units to reach a positive multiple of six that is not divisible by nine.',
     lambda n: next(i for i in range(13) if (n+i)%6==0 and (n+i)%9)),
    (bounce, 'Count indices strictly higher or strictly lower than both immediate neighbors. Ties do not count.',
     'trips', 'Fewest trips for n boxes. Alternating capacities 3 then 2 starting with 3. Empty load needs zero trips.',
     lambda n: next(i for i in range(n+1) if 5*(i//2)+3*(i%2)>=n)),
]


def bank():
    rng = Random(2201)
    for a, spec, b, rule, ref in RULES:
        xs = [[1,2,3,2,2,4], [3,-1,0,2,-2,1], [], [2,2,2,2,2,1,0,-1,-1,2]]
        xs += [[-4], [-2,-3,-3], [0,0,0], [1,0,-1,0,1], [4,3,2,1]]
        xs += [[rng.randrange(-4,6) for _ in range(k)] for k in range(6,23)]
        ns = [7,11,0,1]+[i for i in range(2,41) if i not in (7,11)]
        one = [([x],a(x)) for x in xs]
        two = [([n],ref(n)) for n in ns]
        caller = [([x],ref(a(x))) for x in xs]
        yield (a.__name__+'_'+b, 'Both the measurement and conversion ignore boundary rules.',
               (a.__name__,'xs', 'Given a list of integers xs, return an integer. '+spec,
                'len(xs)',one[:4],one[4:]),
               (b,'n','Given a nonnegative integer n, return an integer. '+rule,
                'n',two[:4],two[4:]),
               ('xs', f'{b}({a.__name__}(xs))', caller[:2],caller[2:]))


TASKS = tuple(bank())
