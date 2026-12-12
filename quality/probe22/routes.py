"""Pair routed top-eight sets strictly by request, decode step, layer and position."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from quality.probe22.report import telemetry, read


def blocks(lines):
    values = {}
    request = -1
    step = None
    for line in lines:
        tag, length, *ids = line.split()
        length = int(length)
        if tag in ('begin','step'):
            if step is not None:
                yield request,step,size,values
                values = {}
            if tag=='begin':
                request += 1
                size = length
                step = None
            else:
                if length != (0 if step is None else step+1):
                    raise ValueError('Skipped decode step')
                step = length
            continue
        slot = int(tag)
        if slot in values or len(ids)!=length*8 or step is None:
            raise ValueError('Unexpected routed tensor')
        rows = [tuple(map(int,ids[j:j+8])) for j in range(0,len(ids),8)]
        if any(len(set(r))!=8 or min(r)<0 or max(r)>=256 for r in rows):
            raise ValueError('Bad expert set')
        values[slot] = rows
    if step is not None:
        yield request,step,size,values


def measure(lines, start, rows, width=8, control=False):
    hist = defaultdict(Counter)
    layers = defaultdict(Counter)
    counts = Counter()
    check = Counter()
    for req,step,size,slots in blocks(lines):
        if size!=rows[req]['prompt_tokens'] or step!=counts[req]:
            raise ValueError('Misaligned input')
        counts[req] += 1
        tag = 'decode' if step else 'prompt'
        for i in range(width):
            passes = [slots[k+i] for k in (start,40,40+width)]
            if any(len(batch)!=(1 if step else size) for batch in passes):
                raise ValueError('Wrong token count')
            for triple in zip(*passes):
                for a,b in ((0,1),(1,2),(0,2)):
                    change = len(set(triple[b])-set(triple[a]))
                    pair = str(a+1)+str(b+1)
                    if control and req==0:
                        check[change] += 1
                        continue
                    hist[tag+pair][change] += 1
                    layers[str(start+i)][change] += int((a,b)==(0,1))
    if [counts[i] for i in range(len(rows))]!=[r['tokens'] for r in rows] or len(counts)!=len(rows):
        raise ValueError('Missing request')
    return dict(control=[check[j] for j in range(9)],pairs={k:[v[j] for j in range(9)] for k,v in hist.items()},
                by_layer_12={k:[v[j] for j in range(9)] for k,v in layers.items()})


def stats(hist):
    total = sum(hist)
    return dict(positions=total,changed=total-hist[0],replaced=sum(i*n for i,n in enumerate(hist)),
                mean=round(sum(i*n for i,n in enumerate(hist))/total,4))


def collect(folder,regions):
    result = {}
    for start in (12,16,20,28):
        load,*rows = read(folder/f'{start}.jsonl')
        original = start==28
        baseline = regions[str(12 if original else start)]['code'][:4]
        if not original:
            baseline = baseline[:1]+baseline
        if (load['start']!=start or len(rows)!=len(baseline) or
                [r['prompt_tokens'] for r in rows]!=[r['prompt_tokens'] for r in baseline]):
            raise ValueError('Unmatched prompts')
        with (folder/f'{start}.ids').open() as stream:
            data = measure(stream,12,rows,16) if original else measure(stream,start,rows,control=True)
        result[start] = dict(**data,**telemetry(folder,start),rows=rows)
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('regions',type=Path)
    args = parser.parse_args()
    print(json.dumps(collect(args.folder,json.loads(args.regions.read_text())),indent=2))
