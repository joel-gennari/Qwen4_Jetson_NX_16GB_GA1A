"""Public examples, hidden scoring data and a disjoint small-input screen, fixed before generation."""
from itertools import groupby, product
from random import Random


def valley_days(xs):
    totals = [sum(xs[:i]) for i in range(len(xs)+1)]
    return sum(a >= 0 > b for a, b in zip(totals, totals[1:]))


def revisits(xs):
    return sum(x in xs[:i] and x != xs[i-1] for i,x in enumerate(xs))


def hot_span(xs):
    return max([0]+[j-i for i in range(len(xs)) for j in range(i+1,len(xs)+1)
                    if all(x >= 0 for x in xs[i:j]) and xs[i:j].count(0) <= 1])


def cropped(xs):
    return sum(n-2 for _,g in groupby(xs) if (n := len(list(g))) > 2)


def cart_steps(xs):
    return sum(abs(b-a) for a,b in zip([0]+xs,xs+[0]))


def no_return(xs):
    return sum(all(v < x for v in xs[i+1:]) for i,x in enumerate(xs))


def walls(xs):
    return sum(max(0, min(max(xs[:i]),max(xs[i+1:]))-xs[i]) for i in range(1,len(xs)-1))


def delay(xs):
    # Earliest service of item i occurs at its own arrival or after earlier work.
    times = sorted(xs)
    return sum(max(t + i-j for j,t in enumerate(times[:i+1]))-x for i,x in enumerate(times))


def until_even(xs):
    return sum(next((j-i for j in range(i+1,len(xs)) if xs[j]%2 == 0),0)
               for i,x in enumerate(xs) if x%2)


def spare_keys(xs):
    return sum(len(set(xs[:i]) & set(xs[i:])) for i in range(1,len(xs)))


def neutral(xs):
    return sum(sum(xs[i:j])==0 for i in range(len(xs)) for j in range(i+1,len(xs)+1))


def burst_charge(xs):
    return sum(max(0,max(g)) for above,g in groupby(xs, key=lambda x:x>0) if above)


RULES = (
    (valley_days, 'Start balance at 0. Apply each change. Count transitions from a nonnegative balance to a negative balance.',
     'arrears', 'Charge 7 units for each group of three incidents or part thereof. Waive the first incident altogether.',
     lambda n: 7*((max(0,n-1)+2)//3)),
    (revisits, 'Each integer is a page ID. Count visits to previously seen pages except immediate repeats.',
     'resets', 'Return the least nonnegative extra visits needed to make the total an odd multiple of 4.',
     lambda n: (4-n)%8),
    (hot_span, 'Length of the longest contiguous span with no negative readings and at most one zero. Allow empty.',
     'duty', 'Return active minutes in the first n minutes of a repeating cycle of 4 active then 3 idle minutes, starting active.',
     lambda n: sum(i%7 < 4 for i in range(n))),
    (cropped, 'For each maximal run of identical integers, discard its first and last items, once if singleton. Count remaining items.',
     'records', 'Count positive record IDs up to n inclusive whose decimal representation contains the digit 2 at least once.',
     lambda n: sum('2' in str(i) for i in range(1,n+1))),
    (cart_steps, 'Find total distance to visit these number-line coordinates in order from 0 and finally return to 0.',
     'odometer', 'Display distance rounded to nearest multiple of 6. Ties go to the neighboring multiple divisible by 12.',
     lambda n: min(range(0,n+7,6),key=lambda x:(abs(n-x),x%12))),
    (no_return, 'Count positions whose value is strictly greater than every value to their right. Include the last if present.',
     'inspection', 'Count integers in 1 through n divisible by exactly one of 4 and 6.',
     lambda n: n//4+n//6-2*(n//12)),
    (walls, 'Each integer is a column height, possibly negative. Return total trapped water at unit widths after filling to spill level, zero if empty.',
     'overflow', 'Minimum number of 5-unit or 8-unit bottles with exactly n units of total capacity. Return -1 if impossible.',
     lambda n: min((i+j for i in range(n//5+1) for j in range(n//8+1) if 5*i+8*j==n),default=-1)),
    (delay, 'Integer arrival times may be negative and unsorted. One clerk serves arrivals in chronological order, taking 1 time unit per customer. Return total waiting time before service, starting idle.',
     'refund', 'Refund 3 per complete block of 4 waiting units. Double the refund for every third such block only.',
     lambda n: 3*(n//4+n//12)),
    (until_even, 'For each odd entry, add its index distance to the first later even entry. Add zero if absent. Return the sum.',
     'batch_cost', 'Each batch of up to 5 items costs 8 units. If the last batch has only 1 or 2 items it costs 5 instead. Return minimum total cost, zero if empty.',
     lambda n: 8*(n//5)+(0,5,5,8,8)[n%5]),
    (spare_keys, 'At each cut between adjacent integers, count distinct values appearing on both sides. Return the sum across cuts.',
     'shelf', 'Return the smallest square number strictly greater than n.',
     lambda n: next(k*k for k in range(1,n+2) if k*k>n)),
    (neutral, 'Count all nonempty contiguous slices with sum zero. Identical slices at different positions count separately.',
     'coupons', 'Count coupons for n transactions. Each complete group of 4 earns one coupon except every fifth group earns two instead.',
     lambda n: n//4+n//20),
    (burst_charge, 'Return the sum of the maximum reading of each maximal contiguous run of strictly positive readings. Empty sum is zero.',
     'bills', 'Fewest days needed for n units. Daily capacities cycle 2, 3, 4, 2, 3, 4 and so on. Zero units need zero days.',
     lambda n: next(i for i in range(n+1) if 9*(i//3)+(0,2,5)[i%3]>=n)),
)

PUBLIC_LISTS = [[3,1,1,3,2],[-2,1,-2,4,3,-1],[],[0,0,0,0,0]]
PUBLIC_NUMBERS = [0,1,7,13]
rng = Random(2307)
HELD_LISTS = [[-3],[-2,2],[2,-2,2,-2,2],[-1]*7,[4,1,0,1,4],[1,1,0,0,1,1]]
HELD_LISTS += [[rng.randint(-4,4) for _ in range(length)] for length in range(6,25)]
HELD_NUMBERS = list(range(41,91))
SEARCH_LISTS = [list(seq) for k in range(1,5) for seq in product((-1,0,1),repeat=k)]
SEARCH_NUMBERS = [n for n in range(41) if n not in PUBLIC_NUMBERS]


def cases(fn, values):
    return [([x],fn(x)) for x in values]


def project(a, spec, b, rule, ref):
    return (a.__name__+'_'+b, 'The input measurement and the billing or display conversion need separate fixes.',
            (a.__name__, 'xs', 'Given a list xs of integers, return an integer. '+spec,
             'len(xs)', cases(a,PUBLIC_LISTS), cases(a,HELD_LISTS)),
            (b, 'n', 'Given a nonnegative integer n, return an integer. '+rule,
             'n', cases(ref,PUBLIC_NUMBERS), cases(ref,HELD_NUMBERS)),
            ('xs',f'{b}({a.__name__}(xs))',cases(lambda xs:ref(a(xs)),PUBLIC_LISTS[:2]),
             cases(lambda xs:ref(a(xs)),HELD_LISTS)))


TASKS = tuple(project(*rule) for rule in RULES)
SEARCH = {task[0]:(cases(rule[0],SEARCH_LISTS), cases(rule[4],SEARCH_NUMBERS))
          for task,rule in zip(TASKS,RULES)}
