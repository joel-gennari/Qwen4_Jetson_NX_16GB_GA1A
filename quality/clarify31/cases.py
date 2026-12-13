"""Restricted worker fixtures. These are never sent to the Jetson."""
from random import Random

BANK = {
    'tail_fees': lambda xs,k: sum(x-k for x in xs if x>k),
    'range_count': lambda xs,k: sum(0<abs(x)<k for x in xs),
    'support': lambda xs,k: sum(xs.count(x)==k for x in set(xs) if x>0),
    'restock': lambda xs,k: sum(max(k-x,0) for x in xs),
    'fastest': lambda xs,k: -min(((x,-i) for i,x in enumerate(xs) if x>k), default=(0,1))[1],
    'ledger': lambda xs,k: sum(abs(b-a)>=k for a,b in zip(xs,xs[1:])),
    'renewals': lambda xs,k: sum([x for x in xs if x>0][-k:]),
    'sensors': lambda xs,k: sum(x>=k and len(xs)*x>sum(xs) for x in xs),
    'boundary': lambda xs,k: sum(0<=x<k for x in xs),
    'handoffs': lambda xs,k: sum(x for i,x in enumerate(xs,1) if i%k==0),
    'violations': lambda xs,k: next((i for i,x in enumerate(xs) if x>k),len(xs)),
    'odd_day': lambda xs,k: sum(x%k==0 for x in xs[::2]),
}


def cases(fn):
    big=2**53+3
    pairs=[([],1), ([big,big+1],2), ([big+1,big],1), ([-1,0,1,1,2],1),
           ([2,2,2,3,3,-1],2), ([5,6,4,4,5],3), ([-8,1,-2,0],3),
           ([3,0,-4,4,-1],2), ([0],3), ([0,2,2,-2,0,1],2)]
    rng=Random(3131)
    while len(pairs)<82:
        pair=([rng.randint(-6,8) for _ in range(rng.randint(1,14))],rng.randint(1,6))
        if pair not in pairs:
            pairs.append(pair)
    return ([(args,fn(*args)) for args in pairs[:42]],
            [((xs,k),fn(xs[::2],k)-fn(xs[1::2],k)) for xs,k in pairs[42:]])
