"""Score complete five12 vs sign-only vs reuse measurements in nanoseconds."""
from pathlib import Path
from statistics import median
import sys

WEIGHTS = {'xs':3, 's':1}


def score(raw):
    lines = iter(raw.splitlines())
    rows = {}
    for p in (0,1):
        for label in WEIGHTS:
            for unique in (0,8,24,40):
                if next(lines,'') != f'parity {label} {p} {unique} {2048*40*3}':
                    raise ValueError('Missing parity checks')
                if unique < 24:
                    continue
                samples = []
                for r in range(20):
                    fields = next(lines,'').split()
                    ns = tuple(map(int,fields[5:]))
                    if (fields[:5] != ['timing',label,str(p),str(unique),str(r)]
                            or len(ns) != 4 or min(ns) <= 0):
                        raise ValueError('Bad timing rotation')
                    samples.append(ns)
                rows[p,label,unique] = tuple(map(median,zip(*samples)))
    if list(lines) != ['complete']:
        raise ValueError('Incomplete or extra output')
    return rows


def passes(rows, p, label, mode):
    realistic = rows[p,label,24]
    distinct = rows[p,label,40]
    return 100*realistic[mode] <= 95*realistic[0] and distinct[mode] <= distinct[0]


def select(rows):
    chosen = {}
    for label in WEIGHTS:
        modes = [m for m in (1,2,3) if passes(rows,0,label,m)]
        chosen[label] = min(modes, key=lambda m: rows[0,label,24][m], default=0)
    return chosen


def weighted(rows, chosen, p, unique):
    times = [rows[p,k,unique] for k in WEIGHTS]
    base = sum(w*v[0] for w,v in zip(WEIGHTS.values(),times))
    trial = sum(w*rows[p,k,unique][chosen[k]] for k,w in WEIGHTS.items())
    return base,trial


def qualified(rows):
    chosen = select(rows)
    if any(m and not passes(rows,1,k,m) for k,m in chosen.items()):
        return {}
    for p in (0,1):
        base,trial = weighted(rows,chosen,p,24)
        if 100*trial > 95*base:
            return {}
    return chosen


if __name__ == '__main__':
    rows = score(Path(sys.argv[1]).read_text())
    choice = select(rows)
    print('pass format distinct five12_us spread_us pair4_us pair8_us gains_pct')
    for key,v in rows.items():
        print(*key,*(f'{x/1000:.3f}' for x in v),*(f'{100*(1-x/v[0]):.2f}' for x in v[1:]))
    print('Discovery',choice)
    for p in (0,1):
        for n in (24,40):
            a,b = weighted(rows,choice,p,n)
            print('Weighted gain %',p,n,f'{100*(1-b/a):.2f}')
    print('Eligible',qualified(rows) or 'none')
