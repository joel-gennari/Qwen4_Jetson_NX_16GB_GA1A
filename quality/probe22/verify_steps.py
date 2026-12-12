"""Check two routed evaluations at each selected physical layer on a separate trace."""
from collections import Counter
import json
from pathlib import Path
import sys
from quality.probe22.expert_report import LAYERS
from quality.probe22.report import telemetry,read
from quality.probe22.routes import blocks,stats


def mark_second(lines):
    seen = set()
    for line in lines:
        tag,rest = line.split(' ',1)
        if tag in ('begin','step'):
            seen.clear()
        else:
            slot = int(tag)
            if slot in seen:
                if slot not in LAYERS:
                    raise ValueError('Unexpected repeated expert layer')
                line = f'{slot+40} {rest}'
            seen.add(slot)
        yield line


def verify(folder,arms):
    load,*rows = read(folder/'0.jsonl')
    if load['start']!=0 or [r['param'] for r in rows]!=arms[1:]*4:
        raise ValueError('Unmatched diagnostic')
    hist = {name:Counter() for name in ('fixed','trained')}
    counts = Counter()
    with (folder/'0.ids').open() as stream:
        for req,step,n,slots in blocks(mark_second(stream)):
            if n!=rows[req]['prompt_tokens'] or set(slots)!=set(range(40))|{40+k for k in LAYERS}:
                raise ValueError('Missing or extra layer')
            counts[req]+=1
            for layer in LAYERS:
                a,b = slots[layer],slots[layer+40]
                if len(a)!=len(b) or len(a)!=(1 if step else n):
                    raise ValueError('Mismatched positions')
                for x,y in zip(a,b):
                    hist['trained' if req%2 else 'fixed'][len(set(y)-set(x))]+=1
    if [counts[j] for j in range(8)]!=[r['tokens'] for r in rows]:
        raise ValueError('Incomplete trace')
    return dict(**telemetry(folder,0),arms={k:stats([v[i] for i in range(9)]) for k,v in hist.items()})


if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1]),json.loads(Path(sys.argv[2]).read_text())['arms']),indent=2))
