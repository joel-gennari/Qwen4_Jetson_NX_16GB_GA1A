from pathlib import Path
from statistics import median
import sys

def winners(log):
    lines=log.splitlines()
    if lines[-1]!='complete':
        raise ValueError('Incomplete probe')
    modes=[]
    for op in ['gate','xxs','xs','s']:
        n=73728 if op=='gate' else 294912
        if f'{op} 0/{n} differing or nonfinite' not in lines:
            raise ValueError('Missing parity check')
        rows=[list(map(float,line.split()[1:])) for line in lines if line.startswith(op+' ') and '/' not in line]
        if len(rows)!=12 or any(len(row)!=3 or not all(0<x<1e6 for x in row) for row in rows):
            raise ValueError('Invalid timing set')
        times=list(map(median,zip(*rows)))
        best=times.index(min(times))
        pick=best if times[best]<0.99*times[0] else 0
        print(op,*(round(t,3) for t in times),pick,round((times[pick]/times[0]-1)*100,2),flush=True)
        modes.append(pick)
    return modes

if __name__=='__main__':
    winners(Path(sys.argv[1]).read_text())
