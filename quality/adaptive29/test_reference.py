"""Independent gold answers for the synthetic prompt batching repairs."""
from collections import Counter
from itertools import combinations, groupby, product
import unittest

from quality.adaptive29.cases import BANK
from quality.direct25.cases import cases


def expected(xs, k):
    counts = Counter(xs)
    n = len(xs)
    positions = {v: [i for i,x in enumerate(xs) if x==v] for v in counts}
    once = 0
    for indices in positions.values():
        for j,i in enumerate(indices):
            if j and i-indices[j-1]<=k and (j==1 or i-indices[j-2]>k):
                once += 1
    adjacent_duplicates = {key for key,run in groupby(xs) if len(list(run))>1}
    minima = {}
    for i,x in enumerate(xs):
        block = i//k
        minima[block] = min(minima.get(block,abs(x)),abs(x))
    residues = Counter(x%k for x in xs)
    pairs = sum(c*(c-1)//2 for c in residues.values()) - sum(c*(c-1)//2 for c in counts.values())
    suffix = reset = 0
    for x in reversed(xs):
        suffix += x
        if x<0 and suffix>k:
            reset += 1
    windows = zip(*(xs[i:] for i in range(k)))
    return dict(
        rewind=once,
        relay_cost=sum(minima.values()),
        spokes=pairs,
        border=sum(all(xs[i]==xs[n-size+i] for i in range(size))
                   for size in range(1,k+1) if 2*size<=n),
        crossing=sum(min(a,b)<k<max(a,b) for a,b in zip(xs,xs[1:])),
        stillness=sum(all(abs(a-b)<=1 for a,b in combinations(w,2)) for w in windows),
        shelf_life=sum(v not in adjacent_duplicates and counts[v]>=k for v in counts),
        reset_cost=reset,
        openings=sum(sum(run)>=k for positive,run in groupby(xs,lambda v:v>0) if positive),
        mirror_cost=sum(abs(a-b) for a,b in zip(xs[:min(k,n//2)],reversed(xs))),
        fees=sum(k+(count-1)*abs(x) for x,count in counts.items()),
        ticket=sum(sorted(xs[i+1:])[k-1]<x for i,x in enumerate(xs) if i+k<n),
    )


class Independent(unittest.TestCase):
    def test_all_scores(self):
        count = 0
        for name,fn in BANK.items():
            direct,caller = cases(fn)
            for (xs,k),value in direct:
                self.assertEqual(expected(xs,k)[name],value,(name,xs,k))
            for (xs,k),value in caller:
                result = expected(xs[::2],k)[name]-expected(xs[1::2],k)[name]
                self.assertEqual(result,value,(name,xs,k))
            count += len(direct)+len(caller)
        self.assertEqual(count,984)

    def test_bounded_domain(self):
        for n in range(6):
            for values in product((-2,0,2),repeat=n):
                xs = list(values)
                for k in (1,2,3):
                    self.assertEqual(expected(xs,k),{name:fn(xs,k) for name,fn in BANK.items()},(xs,k))
