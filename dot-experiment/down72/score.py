"""Score the new replay and preserve qualified modes on failed comparisons."""
from pathlib import Path
from statistics import median
import sys

# warps, activation staging, selector staging, pairs of rows per warp
MODES=((4,1,0,4),(8,1,0,4),(16,1,0,4),(4,1,0,8),(8,1,0,8),(16,1,0,8),
       (8,1,0,2),(2,1,0,8),(4,1,1,4),(8,1,1,4),(8,0,0,4),(2,1,0,4),(4,1,0,2))
TYPES=('xs','xxs','s')
PRIOR={'xs':7,'xxs':0,'s':7}


def score(raw):
    lines=iter(raw.splitlines())
    data={}
    for seed in range(2):
        for kind in TYPES:
            for ids in (0,8,24,40):
                if next(lines,'')!=f'parity {kind} {seed} {ids} {81920*len(MODES)}':
                    raise ValueError('Invalid parity count')
                if ids<24:
                    continue
                samples=[]
                for i in range(24):
                    line=next(lines,'').split()
                    if line[:5]!=['timing',kind,str(seed),str(ids),str(i)]:
                        raise ValueError('Timing sequence')
                    vals=list(map(int,line[5:]))
                    if len(vals)!=len(MODES)+1 or min(vals)<=0:
                        raise ValueError('Incomplete timing')
                    samples.append(vals)
                data[seed,kind,ids]=tuple(map(median,zip(*samples)))
    if list(lines)!=['complete']:
        raise ValueError('Incomplete probe')
    return data


def select(data,kind):
    prior=PRIOR[kind]
    def eligible(seed,m):
        a,b=data[seed,kind,24],data[seed,kind,40]
        return a[m]<=.90*a[0] and b[m]<=b[0] and a[m]<a[prior] and b[m]<=b[prior]
    valid=[m for m in range(1,len(MODES)+1) if eligible(0,m)]
    if valid:
        m=min(valid,key=lambda k:data[0,kind,24][k])
        if eligible(1,m):
            return m
    if prior and all(data[s,kind,24][prior]<=.9*data[s,kind,24][0]
                     and data[s,kind,40][prior]<=data[s,kind,40][0] for s in (0,1)):
        return prior
    return 0


def reduction(data,seed):
    def total(winners):
        return sum(n*data[seed,k,24][select(data,k) if winners else 0]
                   for k,n in zip(TYPES,(24,8,8)))
    return 1-total(True)/total(False)


if __name__=='__main__':
    data=score(Path(sys.argv[1]).read_text())
    for k,row in data.items():
        print(*k,*row)
    for kind in TYPES:
        print(kind,'selected',select(data,kind))
    for seed in (0,1):
        print(seed,'weighted 24 reduction',round(100*reduction(data,seed),2))
