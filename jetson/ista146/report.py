"""Recompute mixed-precision results from public timing and grading receipts."""
from hashlib import sha256
import json
from pathlib import Path
import re

from jetson.ista143.report import require
from jetson.ista144 import report as control
from jetson.ista146.review import known
from jetson.ista146.screen import orders, TYPES

ROOT = control.ROOT.parent/'lab-146'


def collect(folder):
    profile = (folder/'profile').read_text()
    rows = list(map(json.loads,(folder/'events').read_text().splitlines()))
    buffers = {}
    for i, order in enumerate(orders(profile)):
        for arm in order:
            work = folder/f'{i}-{arm}'
            buffers[work.name] = [line.split(' I ')[-1] for line in
                                  (work/'allocations.txt').read_text().splitlines()]
    return dict(profile=profile,rows=rows,buffers=buffers,
                additional=json.loads((folder/'grades.json').read_text()))


def allocations(lines,k,batch,key,value):
    for arg in ('n_batch','n_ubatch'):
        values = re.findall(r'llama_context: '+arg+r' += (\d+)', '\n'.join(lines))
        require(values==[str(batch)]*2,'Effective batch')
    sizes = {'f16':320,'q8_0':170}
    actual = []
    for line in lines:
        hit = re.search(r'llama_kv_cache: size = +([\d.]+) MiB \( *(\d+) cells, +10 layers,',line)
        if hit:
            require(int(hit[2])==k*1024 and f'K ({key})' in line and f'V ({value})' in line,'KV type')
            actual.append(float(hit[1]))
    scale = k//32
    require(actual==[(sizes[key]+sizes[value])*scale,sizes[key]*scale/2],'KV size')
    return sum(actual)


def report(profile,rows,buffers,additional):
    previous = json.loads((control.ROOT/'comparison.json').read_text())
    refs = {r['name']:r['tokens'] for r in previous['rows'] if 'name' in r}
    grades = known()
    for g in additional:
        key = g['name'],g['sha256']
        require(key not in grades and type(g['solved']) is bool,'Duplicate or invalid grade')
        if 'unit' in g:
            passed = g['example'] and all(set(g[part])=={'pass'} for part in ('unit','caller'))
        else:
            passed = g['delivery']=='applied' and all(
                g[part]['passed']==g[part]['total']>0 for part in ('first','second','caller'))
        require(passed==g['solved'],'Grade totals')
        grades[key] = g['solved']
    stream = iter(rows)
    plan = orders(profile)
    data = {arm:[] for arm in plan[0]}
    stats = {arm:[] for arm in data}
    recall = {}
    cache = {}
    k,batch = (32,512) if profile=='mixed' else (64,384)
    for i,(jobs,order) in enumerate(zip(control.verified(),plan,strict=True)):
        for arm in order:
            def read():
                row = next(stream)
                require((row['block'],row['k'],row['batch'],row['arm'])==(i,k,batch,arm),'Profile')
                return row

            start = read()
            require((start['key'],start['value'])==TYPES[arm],'Precision')
            cache[arm] = allocations(buffers[f'{i}-{arm}'],k,batch,*TYPES[arm])
            for job in jobs:
                row = read()
                name = job['name']
                require(row['name']==name and row['cached']==0 and row['tokens']==refs[name],'Cold input')
                require(row['finish']=='stop','Incomplete answer')
                key = name,row['sha256']
                require(key in grades,'Unreviewed answer '+name)
                data[arm].append(dict(row,solved=grades[key],budget=job['budget']))
            long_test = i==2 and k==64
            if long_test:
                coding = read()['coding_stats']
                recall[arm] = []
                for kind,code in [('fresh','BLUE'),('edit','GOLD'),('repeat','GOLD')]:
                    row = read()
                    require(row['kind']==kind and row['finish']=='stop' and
                            row['sha256']==sha256(('RED JADE '+code).encode()).hexdigest(),'Recall')
                    require(row['tokens']==64481 and (row['cached']==0 if kind=='fresh'
                            else row['cached']>=64481-512),'Prefix')
                    recall[arm].append(row['seconds'])
            end = read()
            expected = 10359.55 if k==32 else {'values':10041.55,'full':9473.55}[arm]
            require(end['cuda_mib']==[expected,400.71],'Model placement')
            require(end['min_mib']>=1300 and end['max_c']<75,'Guard')
            require(end['routes']==end['coding']==len(jobs)+1+3*long_test and
                    end['graph_hits']>0 and end['four_rows'],'Dispatch')
            stats[arm].append(dict(end,coding_min=coding['min_mib'] if long_test else end['min_mib']))
    require(list(stream)==[dict(restored=True)],'Restore')
    result = {}
    for arm,answers in data.items():
        result[arm] = dict(
            short=control.metrics([r for r in answers if r['budget']==512]),
            pairs=control.metrics([r for r in answers if r['budget']==4096]),
            total=control.metrics(answers),cache_mib=cache[arm],
            coding_min=[s['coding_min'] for s in stats[arm]],
            min_mib=min(s['min_mib'] for s in stats[arm]),
            max_c=max(s['max_c'] for s in stats[arm]),recall_s=recall.get(arm))
    return result


if __name__=='__main__':
    for name in ('mixed','capacity'):
        print(name,json.dumps(report(**json.loads((ROOT/(name+'.json')).read_text())),indent=2))
