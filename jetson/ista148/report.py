"""Validate cold requests, grade bindings, dispatch and three near-limit lookups."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from jetson.ista143.report import require
from jetson.ista144 import report as base
from jetson.ista146.report import allocations
from jetson.ista147.report import PATH, reviewed
from jetson.ista148.review import known

ROOT = PATH.parent.parent/'lab-148'


def report(profile,rows,buffers,additional):
    grades = known()
    for g in additional:
        key = g['name'],g['sha256']
        require(key not in grades,'Repeated review')
        grades[key] = reviewed([g])[key]
    control = json.loads(PATH.read_text())['rows']
    inputs = {r['name']:r['tokens'] for r in control if r.get('k')==64 and 'name' in r}
    require(profile in ('128','192','256','288'),'Profile')
    stream = iter(rows)
    answers,stats,recall = [],[],[]
    for i,jobs in enumerate(base.verified()):
        def read():
            row = next(stream)
            require((row['block'],row['k'],row['batch'],row['profile'])==(i,128,int(profile),profile),'Order')
            return row
        read()
        allocations(buffers[f'{i}-128'],128,int(profile),'q8_0','q8_0')
        for job in jobs:
            row = read()
            name = job['name']
            require(row['name']==name and row['cached']==0 and row['tokens']==inputs[name],'Input')
            require(row['finish']=='stop' and row['gen_ms']>0 and row['generated']>0,'Delivery')
            answers.append(dict(row,budget=job['budget'],solved=grades[name,row['sha256']]))
        if i==2:
            for kind,code in [('fresh','BLUE'),('edit','GOLD'),('repeat','GOLD')]:
                row = read()
                require(row['kind']==kind and row['tokens']==130027,'Context')
                exact = row['finish']=='stop' and row['sha256']==sha256(('RED JADE '+code).encode()).hexdigest()
                require(exact and row['exact'] is True,'Recall receipt')
                require(0<=row['cached']<=row['tokens'] and (not row['cached'] if kind=='fresh'
                        else row['cached']>=row['tokens']-512),'Prefix')
                recall.append((kind,exact,row['seconds'],row['cached']))
        end = read()
        require(end['cuda_mib']==[9747.55,400.71],'Model placement')
        require(end['min_mib']>=1300 and end['max_c']<75,'Guard')
        require(end['routes']==end['coding']==len(jobs)+1+3*(i==2) and
                end['graph_hits']>0 and end['four_rows'],'Dispatch')
        stats.append(end)
    require(list(stream)==[dict(restored=True)],'Restore')
    proposed = sum(r['proposed'] for r in answers)
    accepted = sum(r['accepted'] for r in answers)
    require(0<accepted<=proposed,'Draft')
    return dict(short=base.metrics([r for r in answers if r['budget']==512]),
                projects=base.metrics([r for r in answers if r['budget']==4096]),
                total=base.metrics(answers),proposed=proposed,accepted=accepted,
                min_mib=min(r['min_mib'] for r in stats),max_c=max(r['max_c'] for r in stats),recall=recall)


def collect(folder,profile):
    rows = [json.loads(line) for line in (folder/'raw').read_text().splitlines()]
    buffers = {}
    for line in (folder/'buffers').read_text().splitlines():
        name,text = line.split(':',1)
        buffers.setdefault(name,[]).append(text.split(' I ')[-1])
    keys = {(r['name'],r['sha256']) for r in rows if 'name' in r}
    grades = [g for g in json.loads((folder/'grades.json').read_text()) if (g['name'],g['sha256']) in keys]
    data = dict(profile=profile,rows=rows,buffers=buffers,additional=grades)
    print(report(**data))
    ROOT.mkdir(parents=True,exist_ok=True)
    with (ROOT/f'{profile}.json').open('x') as stream:
        json.dump(data,stream,indent=2)
        stream.write('\n')


if __name__=='__main__':
    if len(sys.argv)==3:
        collect(Path(sys.argv[1]),sys.argv[2])
    else:
        for path in sorted(ROOT.glob('[0-9]*.json')):
            print(path.stem,report(**json.loads(path.read_text())))
