"""Select independently by type, using first-seed service-relative timing only."""
from pathlib import Path
from statistics import median
import sys

# warps, stage activations, stage selectors (always for XXS), row tiles
MODES=((4,1,0,1),(8,1,0,1),(16,1,0,1),(8,1,1,1),(16,1,1,1),
       (8,1,1,2),(8,1,0,2),(8,0,0,2))
TYPES=('xs','xxs','s')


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
    def eligible(seed,m):
        a,b=data[seed,kind,24],data[seed,kind,40]
        return a[m]<=.90*a[0] and b[m]<=b[0]
    valid=[m for m in range(1,len(MODES)+1) if eligible(0,m)]
    if not valid:
        return 0
    m=min(valid,key=lambda k:data[0,kind,24][k])
    return m if eligible(1,m) else 0


if __name__=='__main__':
    data=score(Path(sys.argv[1]).read_text())
    for k,row in data.items():
        print(*k,*row)
    for kind in TYPES:
        print(kind,'selected',select(data,kind))
    for seed in (0,1):
        def time_us(selected):
            return sum(layers*data[seed,k,24][select(data,k) if selected else 0]
                       for k,layers in zip(TYPES,(24,8,8)))/1000
        print(seed,'weighted 24 reduction',round(100*(1-time_us(True)/time_us(False)),2))
