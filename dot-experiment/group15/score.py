"""Require paired speed gains across two seeds, no all-distinct regression."""
from collections import Counter
from pathlib import Path
from statistics import median
import sys

WEIGHTS = {16:6723,20:14276,24:18727,28:14964,32:9190}
# warps, minimum residency, unroll, decoder, inline vote
MODES = ((4,7,1,0,0), (4,8,2,0,0), (4,8,2,1,0), (4,7,1,2,0), (4,8,2,2,0),
         (4,7,1,0,1), (4,8,2,0,1), (4,8,2,1,1), (4,8,2,2,1))


def pairs(n, skew):
    if not n:
        used = Counter(i%11 for i in range(40) if i%7)
    elif skew:
        return 2*((40-n)//4)
    else:
        used = Counter(i%n for i in range(40))
    return sum(x//2 for x in used.values())


def score(raw):
    lines = iter(raw.splitlines())
    for mode in range(10):
        tag,idx,regs,shared,local = next(lines,'').split()
        if ((tag,int(idx)) != ('resources',mode) or int(regs)<1 or int(shared)<1024 or int(local)<0):
            raise ValueError('Kernel resources')
    data = {}
    for p in range(2):
        for n in (0,*WEIGHTS,40):
            for skew in range(1+int(n in WEIGHTS)):
                if next(lines,'') != f'parity {p} {n} {skew} {pairs(n,skew)} 184320':
                    raise ValueError('Missing parity or wrong pairing')
                if not n:
                    continue
                samples = []
                for r in range(20):
                    tag,*vals = next(lines,'').split()
                    parsed = list(map(int,vals))
                    if tag!='timing' or parsed[:4]!=[p,n,skew,r] or len(parsed)!=14 or min(parsed[4:])<=0:
                        raise ValueError('Invalid timing')
                    samples.append(parsed[4:])
                data[p,n,skew] = tuple(map(median,zip(*samples)))
    if list(lines) != ['complete']:
        raise ValueError('Incomplete probe')
    return data


def groups(data,p,mode):
    def weighted(m):
        return sum(w*data[p,n,s][m] for n,w in WEIGHTS.items() for s in (0,1))
    return (weighted(mode)/weighted(0), *(data[p,n,s][mode]/data[p,n,s][0]
                                        for n,s in ((24,0),(24,1),(40,0))))


def qualified(data):
    result = []
    for m in range(1,10):
        scores = [groups(data,p,m) for p in (0,1)]
        if all(gain <= .95 and balanced <= .95 and skew <= .95 and distinct <= 1
               for gain,balanced,skew,distinct in scores):
            result.append(MODES[m-1])
    return result


if __name__ == '__main__':
    data = score(Path(sys.argv[1]).read_text())
    print('pass mode reductions_pct: weighted balanced24 skew24 distinct40')
    for p in (0,1):
        for m in range(1,10):
            print(p,m,*(f'{100*(1-x):.2f}' for x in groups(data,p,m)))
    print('Eligible',qualified(data) or 'none')
