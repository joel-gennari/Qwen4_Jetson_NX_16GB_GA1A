"""Recompute the matched coding and near-limit measurements from aggregate receipts."""
from hashlib import sha256
import json
from pathlib import Path

from jetson.ista143.report import require
from jetson.ista144 import report as base
from jetson.ista146.report import allocations
from jetson.ista147.review import known
from jetson.ista147.screen import ORDER

PATH = base.ROOT.parents[1]/'2026-12-27/lab-147/comparison.json'


def reviewed(additional):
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
        grades[key] = passed
    return grades


def screen(rows, buffers, additional):
    grades = reviewed(additional)
    start,*answers,end,stop,restore = rows
    require(start['k']==128 and start['batch']==256 and start['cache']=='q8_0','Profile')
    allocations(buffers,128,256,'q8_0','q8_0')
    require(end['cuda_mib']==[9747.55,400.71] and end['min_mib']>=1300 and end['max_c']<75,'Guard')
    require(end['routes']==end['coding']==9 and end['graph_hits']>0 and end['four_rows'],'Dispatch')
    data = []
    for job,row in zip(base.verified()[0],answers,strict=True):
        require(row['name']==job['name'] and row['finish']=='stop' and row['cached']==0
                and row['k']==128 and row['block']==0,'Delivery')
        data.append(dict(row,solved=grades[row['name'],row['sha256']]))
    rate = 1000*sum(r['generated'] for r in data)/sum(r['gen_ms'] for r in data)
    control = [r for r in json.loads(PATH.read_text())['rows']
               if r.get('k')==64 and r.get('block')==0 and 'name' in r]
    require([(r['name'],r['tokens']) for r in control]==[(r['name'],r['tokens']) for r in data],'Input')
    require(rate < .95*1000*sum(r['generated'] for r in control)/sum(r['gen_ms'] for r in control)
            and stop==dict(stop='speed',rate=rate) and restore==dict(restored=True),'Early stop')
    return base.metrics(data)


def report(rows, buffers, additional):
    grades = reviewed(additional)
    inputs = {}
    answers = {64:[],128:[]}
    stats = {64:[],128:[]}
    stream = iter(rows)
    for i,(jobs,order) in enumerate(zip(base.verified(),ORDER,strict=True)):
        for k in order:
            def read():
                row = next(stream)
                require((row['block'],row['k'])==(i,k),'Order')
                return row
            start = read()
            require(start['batch']==256 and start['cache']=='q8_0','Profile')
            allocations(buffers[f'{i}-{k}'],k,256,'q8_0','q8_0')
            for job in jobs:
                row = read()
                name = job['name']
                require(row['name']==name and row['cached']==0 and
                        row['tokens']==inputs.setdefault(name,row['tokens']),'Prompt')
                require(row['finish']=='stop' and row['gen_ms']>0,'Delivery')
                key = name,row['sha256']
                require(key in grades,'Missing review for '+name)
                answers[k].append(dict(row,budget=job['budget'],solved=grades[key]))
            long_test = i==2 and k==128
            if long_test:
                for kind,code in [('fresh','BLUE'),('edit','GOLD'),('repeat','GOLD')]:
                    row = read()
                    require(row['kind']==kind and row['finish']=='stop' and row['exact'] and
                            row['sha256']==sha256(('RED JADE '+code).encode()).hexdigest(),'Recall')
                    require(130000<=row['tokens']<=130048 and (row['cached']==0 if kind=='fresh'
                            else row['cached']>=row['tokens']-512),'Prefix')
            end = read()
            require(end['cuda_mib']==[10359.55 if k==64 else 9473.55,400.71],'Model placement')
            require(end['min_mib']>=1300 and end['max_c']<75,'Guard')
            require(end['routes']==end['coding']==len(jobs)+1+3*long_test and
                    end['graph_hits']>0 and end['four_rows'],'Dispatch')
            stats[k].append(end)
    require(list(stream)==[dict(restored=True)],'Restore')
    result = {}
    for k,data in answers.items():
        proposed = sum(r['proposed'] for r in data)
        accepted = sum(r['accepted'] for r in data)
        require(0<accepted<=proposed,'No drafting')
        result[k] = dict(short=base.metrics([r for r in data if r['budget']==512]),
                         projects=base.metrics([r for r in data if r['budget']==4096]),
                         total=base.metrics(data),accepted=accepted,proposed=proposed,
                         min_mib=min(r['min_mib'] for r in stats[k]),
                         max_c=max(r['max_c'] for r in stats[k]))
    return result


if __name__ == '__main__':
    print(json.dumps(report(**json.loads(PATH.read_text())),indent=2))
    print(screen(**json.loads(PATH.with_name("five.json").read_text())))
