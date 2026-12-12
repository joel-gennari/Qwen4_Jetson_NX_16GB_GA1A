"""Reject incomplete or nonfinite Q4_K measurements before reporting medians."""
import math
from pathlib import Path
from statistics import median
import sys


def score(text):
    lines = iter(text.splitlines())
    for rows in (12288,65536,248320):
        if next(lines,None)!=f'OK rows {rows} parity scratch':
            raise ValueError('Missing parity')
        samples = []
        for _ in range(16):
            size,base,scratch = next(lines,'').split()
            pair = float(base),float(scratch)
            if int(size)!=rows or not all(math.isfinite(n) and n>0 for n in pair):
                raise ValueError('Invalid timing')
            samples.append(pair)
        before,after = map(median,zip(*samples))
        yield rows,before,after,100*(1-after/before)
    if next(lines,None) is not None:
        raise ValueError('Extra rows')


if __name__=='__main__':
    results = list(score(Path(sys.argv[1]).read_text()))
    print('rows\tbaseline_us\tscratch_us\treduction_pct')
    for n,b,a,pct in results:
        print(f'{n}\t{b:.3f}\t{a:.3f}\t{pct:.3f}')
    print('Qualifies for further testing' if min(r[-1] for r in results)>=1 else 'Retain baseline')
