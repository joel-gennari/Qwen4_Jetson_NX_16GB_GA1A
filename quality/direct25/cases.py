"""Frozen two-file synthetic patches. References are trusted Python, never supplied to the model."""
import random

from quality.budget21.run import payload


def jumps(xs, k):
    """Count adjacent increases of at least k, ignoring absolute levels."""
    return sum(b-a >= k for a,b in zip(xs,xs[1:]))


def empty_bins(xs, k):
    """Count residues in 0 through k-1 that no value has modulo k."""
    return k - len({x%k for x in xs})


def overbooked(xs, k):
    """Sum the excess copies of each distinct ID beyond its first k copies."""
    return sum(max(0,xs.count(v)-k) for v in set(xs))


def fleet(xs, k):
    """Each positive value is a group needing its own vans of capacity k. Ignore nonpositives. Return total vans."""
    return sum((v+k-1)//k for v in xs if v>0)


def relay(xs, k):
    """Count index pairs i < j at most k positions apart with xs[i] strictly greater than xs[j]."""
    return sum(x>y for i,x in enumerate(xs) for y in xs[i+1:i+1+k])


def alternate(xs, k):
    """Take every kth element starting at index 0. Sum them with alternating signs starting positive."""
    return sum(xs[::2*k])-sum(xs[k::2*k])


def badges(xs, k):
    """Among distinct positive IDs with odd frequency, sum the k smallest or all if fewer."""
    return sum(sorted(v for v in set(xs) if v>0 and xs.count(v)%2)[:k])


def stoppage(xs, k):
    """Count nonempty prefixes whose total is negative and divisible by k."""
    return sum(sum(xs[:i])<0 and sum(xs[:i])%k==0 for i in range(1,len(xs)+1))


def recon(xs, k):
    """Return the minimum absolute difference between k and any nonempty prefix sum. Return k for empty input."""
    return min((abs(k-sum(xs[:i])) for i in range(1,len(xs)+1)), default=k)


def basins(xs, k):
    """Count interior positions at least k lower than both immediate neighbours."""
    return sum(min(a,c)-b>=k for a,b,c in zip(xs,xs[1:],xs[2:]))


def frame(xs, k):
    """Of all consecutive windows of exactly k elements return the largest sum, or zero if none exist."""
    return max((sum(xs[i:i+k]) for i in range(len(xs)-k+1)), default=0)


def unique_frames(xs, k):
    """Count consecutive windows of exactly k elements with exactly one repeated pair and all other values unique."""
    return sum(len(set(xs[i:i+k]))==k-1 for i in range(len(xs)-k+1))


def warmup(xs, k):
    """Return the first zero-based index at which the running sum reaches k or more. Return -1 if never."""
    return next((i for i in range(len(xs)) if sum(xs[:i+1])>=k),-1)


def reserve(xs, k):
    """Return the least nonnegative starting balance making every nonempty prefix balance at least k."""
    return max([0]+[k-sum(xs[:i]) for i in range(1,len(xs)+1)])


def outages(xs, k):
    """Count maximal runs of values strictly below k. Include runs touching either end."""
    return sum(x<k and (i==0 or xs[i-1]>=k) for i,x in enumerate(xs))


def top_band(xs, k):
    """Sum all entries tied for one of the k largest distinct values. Include every occurrence."""
    levels = set(sorted(set(xs))[-k:])
    return sum(x for x in xs if x in levels)


def recall(xs, k):
    """Count positions whose value has already appeared within the previous k positions."""
    return sum(x in xs[max(0,i-k):i] for i,x in enumerate(xs))


def toll(xs, k):
    """Positive entries cost their value except that every kth positive entry is free. Ignore nonpositives."""
    return sum(x for i,x in enumerate((v for v in xs if v>0),1) if i%k)


def at_risk(xs, k):
    """Count cuts between adjacent entries where the absolute difference between left and right sums exceeds k."""
    return sum(abs(sum(xs[:i])-sum(xs[i:]))>k for i in range(1,len(xs)))


def drift(xs, k):
    """Count nonempty contiguous slices with sum exactly k. Overlaps are allowed."""
    return sum(sum(xs[i:j])==k for i in range(len(xs)) for j in range(i+1,len(xs)+1))


def redline(xs, k):
    """Return the largest positive excess of any nonempty suffix sum over k, or zero if none."""
    return max([0]+[sum(xs[i:])-k for i in range(len(xs))])


def balance(xs, k):
    """For each value, count one point for every other entry exactly k larger. Return total points."""
    return sum(xs.count(x+k) for x in xs)


def plateau(xs, k):
    """Count maximal runs of equal integers with length at least k."""
    return sum((i==0 or xs[i-1]!=x) and xs[i:i+k]==[x]*k for i,x in enumerate(xs))


def diverge(xs, k):
    """Sum absolute differences of elements k positions apart, counting each pair once."""
    return sum(abs(x-y) for x,y in zip(xs,xs[k:]))


def slow_lane(xs, k):
    """Return the length of the longest consecutive stretch of values at most k, or zero if none."""
    best = run = 0
    for x in xs:
        run = run+1 if x<=k else 0
        best = max(best,run)
    return best


def batches(xs, k):
    """Split into successive non-overlapping batches of k starting at zero. Sum maxima of complete batches only."""
    return sum(max(xs[i:i+k]) for i in range(0,len(xs)-k+1,k))


def pair_limit(xs, k):
    """Count unordered pairs of distinct indices whose sum is a multiple of k, including zero."""
    return sum((a+b)%k==0 for i,a in enumerate(xs) for b in xs[i+1:])


def overlap(xs, k):
    """Each distinct integer v covers the k integer ticks starting at v. Return the number of distinct covered ticks."""
    return len({x+i for x in xs for i in range(k)})


def cooldown(xs, k):
    """Return the largest number of positions between consecutive appearances of the same ID, capped at k. Default zero."""
    last = {}
    gap = 0
    for i,x in enumerate(xs):
        if x in last:
            gap = max(gap,i-last[x]-1)
        last[x] = i
    return min(gap,k)


def tie_break(xs, k):
    """Return the last index with the smallest absolute distance of its value from k. Return -1 if empty."""
    return min(range(len(xs)),key=lambda i:(abs(xs[i]-k),-i),default=-1)


BANK = {f.__name__:f for f in (
    jumps, empty_bins, overbooked, fleet, relay, alternate, badges, stoppage, recon, basins,
    frame, unique_frames, warmup, reserve, outages, top_band, recall, toll, at_risk, drift,
    redline, balance, plateau, diverge, slow_lane, batches, pair_limit, overlap, cooldown, tie_break
)}
SHORT = ('relay', 'basins', 'outages', 'drift', 'slow_lane', 'tie_break')


def inputs():
    rng = random.Random(251213)
    fixtures = [([3,1,1,-2,4,4],2), ([-5,-3,-4],2), ([2,2,2,2,2],3), ([1],1), ([],4),
                ([0,0],1), ([3,-3,3,-3,3],3), ([-8,0,8],5), ([1,2,3,4,5],3), ([7,-6,7],2)]
    while len(fixtures)<82:
        pair = ([rng.randint(-6,6) for _ in range(rng.randrange(1,13))],rng.randint(1,6))
        if pair not in fixtures:
            fixtures.append(pair)
    return fixtures


def stub(fn):
    return 'len(xs) - 1' if fn in (warmup, tie_break) else 'len(xs)'


def cases(fn):
    pool = inputs()
    def matches(pair):
        return fn(*pair) == len(pair[0]) - int(fn in (warmup, tie_break))

    wrong = next(pair for pair in pool if not matches(pair) and fn(*pair) != 0)
    passed = next(pair for pair in pool if matches(pair))
    pool.remove(wrong)
    pool.remove(passed)
    direct = [(args,fn(*args)) for args in [wrong,passed]+pool[:40]]
    caller = [((xs,k),fn(xs[::2],k)-fn(xs[1::2],k)) for xs,k in pool[40:]]
    return direct, caller


def caller_expr(name):
    return f'{name}(xs[::2], k) - {name}(xs[1::2], k)'


def prompt(fn):
    name = fn.__name__
    direct, _ = cases(fn)
    examples = '\n'.join(f'{name}({xs}, {k}) expected {value}, got {len(xs) - int(fn in (warmup, tie_break))}' for (xs,k),value in direct[:2])
    return f"""Fix this Python bug. xs is a list of integers, k a positive integer. {fn.__doc__}
# metric.py
def {name}(xs, k):
    return {stub(fn)}

# compare.py
from metric import {name}
def contrast(xs, k):
    return {caller_expr(name)}

Review found a failing test and a passing test:
{examples}
Replace only the broken return line in metric.py. Reply with one line starting with return. No fences, explanation, imports, mutation, lambda or walrus. Use Python builtins and comprehensions. Allowed methods are count, index, get, items, keys, values and intersection."""


def fresh():
    for budget, names in ((0,BANK),(512,SHORT)):
        for name in names:
            yield name, dict(payload(prompt(BANK[name]),budget), max_tokens=1536 if budget else 128)
