"""Cross-check all frozen outcomes with alternate, trusted implementations."""
from collections import Counter
from itertools import accumulate, combinations, groupby, product
from math import ceil
import unittest

from quality.direct25.cases import BANK, cases


def expected(xs, k):
    counts = Counter(xs)
    position = range(len(xs))
    pairs = list(combinations(position, 2))
    places = {v: [i for i in position if xs[i] == v] for v in counts}
    gaps = [b-a for indices in places.values() for a,b in zip(indices, indices[1:])]
    runs = [len(list(g)) for _,g in groupby(xs)]
    windows = list(zip(*(xs[j:] for j in range(k))))
    groups = [list(g) for flag,g in groupby(xs, lambda v: v <= k) if flag]
    prefixes = list(accumulate(xs))
    positive = [v for v in xs if v > 0]
    ordered = sorted(counts, reverse=True)
    residues = {v % k for v in xs}
    wanted = sorted(v for v,c in counts.items() if c % 2 and v > 0)
    odds = [v for i,v in enumerate(xs) if i % (2*k) == 0]
    evens = [v for i,v in enumerate(xs) if i % (2*k) == k]
    closest = min((abs(x-k) for x in xs), default=None)
    return {
        'jumps': sum(xs[i] >= xs[i-1]+k for i in position if i),
        'empty_bins': sum(i not in residues for i in range(k)),
        'overbooked': sum(n-k for n in counts.values() if n > k),
        'fleet': sum(ceil(x/k) for x in positive),
        'relay': sum(j-i <= k and xs[i] > xs[j] for i,j in pairs),
        'alternate': sum(odds)-sum(evens),
        'badges': sum(wanted[i] for i in range(min(len(wanted),k))),
        'stoppage': sum(t < 0 and t//k*k == t for t in prefixes),
        'recon': min([abs(t-k) for t in prefixes] or [k]),
        'basins': sum(xs[i]+k <= xs[i-1] and xs[i]+k <= xs[i+1] for i in range(1,len(xs)-1)),
        'frame': max(map(sum, windows), default=0),
        'unique_frames': sum(sum(a == b for a,b in combinations(w,2)) == 1 for w in windows),
        'warmup': min([i for i,t in enumerate(prefixes) if t >= k] or [-1]),
        'reserve': max(0,k-min(prefixes, default=k)),
        'outages': sum(low for low,_ in groupby(xs, lambda x: x < k)),
        'top_band': sum(counts[x]*x for x in ordered[:k]),
        'recall': sum(step <= k for step in gaps),
        'toll': sum(positive)-sum(positive[k-1::k]),
        'at_risk': sum(abs(2*t-sum(xs)) > k for t in prefixes[:-1]),
        'drift': sum(t-s == k for s,t in combinations([0]+prefixes,2)),
        'redline': max(0,max(accumulate(reversed(xs)),default=0)-k),
        'balance': sum(abs(xs[i]-xs[j]) == k for i,j in pairs),
        'plateau': sum(length >= k for length in runs),
        'diverge': sum(abs(xs[i]-xs[j]) for i,j in pairs if j-i == k),
        'slow_lane': max(map(len, groups), default=0),
        'batches': sum(max(w) for i,w in enumerate(windows) if i%k == 0),
        'pair_limit': sum((xs[i]+xs[j])%k == 0 for i,j in pairs),
        'overlap': sum(any(v <= tick < v+k for v in xs)
                       for tick in range(min(xs,default=0),max(xs,default=0)+k)),
        'cooldown': min(k,max(gaps, default=1)-1),
        'tie_break': max((i for i in position if abs(xs[i]-k) == closest),default=-1),
    }


class Reference(unittest.TestCase):
    def test_examples_and_caller(self):
        for name, fn in BANK.items():
            direct, caller = cases(fn)
            for (xs,k), value in direct:
                self.assertEqual(expected(xs,k)[name],value,(name,xs,k))
            for (xs,k), value in caller:
                self.assertEqual(expected(xs[::2],k)[name] - expected(xs[1::2],k)[name],
                                 value,(name,xs,k))

    def test_small_domain(self):
        for size in range(6):
            for values in product((-2,0,2),repeat=size):
                for k in (1,2,3):
                    xs = list(values)
                    self.assertEqual(expected(xs,k),{name:fn(xs,k) for name,fn in BANK.items()},(xs,k))
