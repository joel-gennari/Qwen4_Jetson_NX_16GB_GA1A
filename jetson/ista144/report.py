"""Validate matched blocks and aggregate first attempts with no retries."""
import json
from pathlib import Path
import sys

from jetson.ista143.report import allocations, require
from jetson.ista144.bank import verified
from jetson.ista144.screen import ORDER

ROOT = Path(__file__).parents[2]/'results/2026-12-20/lab-144'


def collect(folder):
    rows = list(map(json.loads,(folder/'events').read_text().splitlines()))
    blocks = {}
    for i, order in enumerate(ORDER):
        for k in order:
            work = folder/f'{i}-{k}'
            blocks[work.name] = dict(
                grades=json.loads((work/'grades.json').read_text()),
                buffers=[line.split(' I ')[-1] for line in (work/'allocations.txt').read_text().splitlines()])
    return dict(rows=rows,blocks=blocks)


def metrics(rows):
    elapsed = sum(r['seconds'] for r in rows)
    return dict(solved=sum(r['solved'] for r in rows),tasks=len(rows),
                missed=[r['name'] for r in rows if not r['solved']],
                cutoffs=sum(r['finish']=='length' for r in rows),
                seconds=round(elapsed,3),prompt_s=round(sum(r['prompt_ms'] for r in rows)/1000,3),
                generated=sum(r['generated'] for r in rows),
                tps=round(1000*sum(r['generated'] for r in rows)/sum(r['gen_ms'] for r in rows),2))


def report(rows,blocks):
    stream = iter(rows)
    results = {32:[],64:[]}
    inputs = {}
    stats = {32:[],64:[]}
    for i,(jobs,order) in enumerate(zip(verified(),ORDER,strict=True)):
        for k in order:
            start = next(stream)
            cache,batch = ('f16',512) if k==32 else ('q8_0',256)
            require((start['block'],start['k'],start['cache'],start['batch'])==(i,k,cache,batch),'Profile')
            block = blocks[f'{i}-{k}']
            allocations(block['buffers'],cache,k)
            for job,grade in zip(jobs,block['grades'],strict=True):
                row = next(stream)
                name = job['name']
                require(row['name']==grade['name']==name and row['sha256']==grade['sha256'],'Binding')
                require((row['block'],row['k'])==(i,k) and row['cached']==0,'Ordering')
                require(row['tokens']==inputs.setdefault(name,row['tokens']),'Input mismatch')
                require(row['finish']=='stop' or (row['finish']=='length' and not grade['solved']),'Delivery')
                results[k].append(dict(row,solved=grade['solved'],budget=job['budget']))
            end = next(stream)
            require((end['block'],end['k'])==(i,k) and end['min_mib']>=1300 and end['max_c']<75,'Guard')
            require(end['routes']==end['coding']==len(jobs)+1 and end['graph_hits']>0 and end['four_rows'],'Dispatch')
            stats[k].append(end)
    require(list(stream)==[dict(restored=True)],'Restore')
    return {str(k):dict(short=metrics([r for r in rows if r['budget']==512]),
                        pairs=metrics([r for r in rows if r['budget']==4096]),
                        min_mib=[r['min_mib'] for r in stats[k]],peak_c=max(r['max_c'] for r in stats[k]),
                        total=metrics(rows)) for k,rows in results.items()}


if __name__=='__main__':
    source = collect(Path(sys.argv[1])) if sys.argv[1:] else json.loads((ROOT/'comparison.json').read_text())
    print(json.dumps(report(**source),indent=2))
