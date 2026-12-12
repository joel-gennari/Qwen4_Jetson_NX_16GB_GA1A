"""Compare the graph's actual routed weights with softmax mass calibration."""
import json
import math
from pathlib import Path
import sys
if __package__:
    from .trial import MODES
else:
    from trial import MODES


def check(rows,lines):
    maximum = 0.
    groups = {}
    item = -1
    for line in lines:
        key,*values = line.split()
        if key=='begin':
            item += 1
        elif key=='step':
            step = int(values[0])
        else:
            slot,width = map(int,values[:2])
            series = list(map(float,values[2:]))
            if not all(math.isfinite(x) and x>=0 for x in series):
                raise ValueError('Invalid weight')
            group = groups.setdefault((item,step,slot),{})
            if key in group or len(series)%width:
                raise ValueError('Duplicate or truncated tensor')
            group[key] = [series[i:i+width] for i in range(0,len(series),width)]
    result = {}
    if [r['mode'] for r in rows]!=list(MODES):
        raise ValueError('Wrong controls')
    for i,row in enumerate(rows):
        mode = row['mode']
        k = int(mode.rstrip('a'))
        sums = []
        for t in range(row['tokens']):
            n = row['prompt_tokens'] if t==0 else 1
            for layer in range(40):
                # llama.cpp gathers the requested logit position before the final MoE.
                if layer == 39:
                    n = 1
                pair = groups.pop((i,t,layer))
                if set(pair)!= {'raw','norm'} or len(pair['raw'])!=n or len(pair['norm'])!=n:
                    raise ValueError('Incomplete layer')
                for raw,actual in zip(pair['raw'],pair['norm']):
                    denom = 8 if mode.endswith('a') else k
                    if len(raw)!=max(k,denom) or len(actual)!=k or raw!=sorted(raw,reverse=True):
                        raise ValueError('Wrong selection width or ordering')
                    expected = [v/sum(raw[:denom]) for v in raw[:k]]
                    maximum = max(maximum,max(abs(x-y) for x,y in zip(expected,actual)))
                    sums.append(sum(actual))
        result[mode] = dict(rows=len(sums),mean_sum=sum(sums)/len(sums))
    if groups or maximum>1e-5:
        raise ValueError('Weight mismatch')
    return dict(modes=result,max_error=maximum)


if __name__=='__main__':
    prefix = sys.argv[1]
    rows = list(map(json.loads,Path(prefix+'.jsonl').read_text().splitlines()))[1:]
    with open(prefix+'.weights') as lines:
        print(json.dumps(check(rows,lines),indent=2))
