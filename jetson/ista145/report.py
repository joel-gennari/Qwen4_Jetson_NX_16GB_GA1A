"""Validate cold replays against the pre-existing reviewed answers by task and digest."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from jetson.ista143.report import allocations, require
from jetson.ista144 import report as control
from jetson.ista145.screen import ORDER

ROOT = control.ROOT.parent/'lab-145'


def collect(folder):
    rows = list(map(json.loads,(folder/'events').read_text().splitlines()))
    buffers = {}
    for i, order in enumerate(ORDER):
        for batch in order:
            work = folder/f'{i}-{batch}'
            buffers[work.name] = [line.split(' I ')[-1] for line in
                                  (work/'allocations.txt').read_text().splitlines()]
            for row in rows:
                if row.get('block')==i and row['batch']==batch and 'name' in row:
                    raw = (work/(row['name']+'.private')).read_bytes()
                    require(sha256(raw).hexdigest()==row['sha256'],'Private answer')
    return dict(rows=rows,buffers=buffers,additional=json.loads((folder/'grades.json').read_text()))


def report(rows,buffers,additional=()):
    previous = json.loads((control.ROOT/'comparison.json').read_text())
    control.report(**previous)
    known = {(g['name'],g['sha256']):g['solved'] for block in previous['blocks'].values()
             for g in block['grades']}
    pairs = {block['grades'][-1]['name']:block['grades'][-1] for block in previous['blocks'].values()}
    for grade in additional:
        key = grade['name'],grade['sha256']
        require(key not in known and type(grade['solved']) is bool,'Unexpected grade')
        if grade['solved']:
            require(grade['delivery']=='applied' and all(
                grade[part]==pairs[grade['name']][part] for part in ('first','second','caller')),
                'Incomplete checks')
        known[key] = grade['solved']
    refs = {(r['k'],r['name']):r for r in previous['rows'] if 'name' in r}
    stream = iter(rows)
    data = {b:[] for b in ORDER[0]}
    stats = {b:[] for b in data}
    recall = {}

    for i,(jobs,order) in enumerate(zip(control.verified(),ORDER,strict=True)):
        for batch in order:
            k = 32 if batch==512 else 64

            def read():
                row = next(stream)
                require((row['block'],row['k'],row['batch'])==(i,k,batch),'Profile')
                return row

            require(read()['cache']=='q8_0','Precision')
            lines = buffers[f'{i}-{batch}']
            allocations(lines,'q8_0',k)
            for arg in ('n_batch','n_ubatch'):
                values = re.findall(r'llama_context: '+arg+r' += (\d+)', '\n'.join(lines))
                require(values==[str(batch)]*2,'Effective batch')
            for job in jobs:
                row = read()
                name = job['name']
                require(row['name']==name and row['cached']==0 and
                        row['tokens']==refs[64,name]['tokens'],'Cold input')
                require(row['finish']=='stop','Incomplete answer')
                key = name,row['sha256']
                require(key in known,'Unreviewed answer '+name)
                data[batch].append(dict(row,solved=known[key],budget=job['budget']))

            long_test = i==2 and batch in (320,384)
            if long_test:
                coding = read()['coding_stats']
                recall[batch] = []
                for kind,code in [('fresh','BLUE'),('edit','GOLD'),('repeat','GOLD')]:
                    row = read()
                    require(row['kind']==kind and row['finish']=='stop' and
                            row['sha256']==sha256(('RED JADE '+code).encode()).hexdigest(),'Recall')
                    require(row['tokens']==64481 and (row['cached']==0 if kind=='fresh'
                            else row['cached']>=64481-512),'Prefix')
                    recall[batch].append(row['seconds'])
            end = read()
            require(end['min_mib']>=1300 and end['max_c']<75,'Guard')
            require(end['routes']==end['coding']==len(jobs)+1+3*long_test and
                    end['graph_hits']>0 and end['four_rows'],'Dispatch')
            stats[batch].append(dict(end,coding_min=coding['min_mib'] if long_test else end['min_mib']))
    require(list(stream)==[dict(restored=True)],'Restore')
    result = {}
    for batch,answers in data.items():
        result[batch] = dict(
            short=control.metrics([r for r in answers if r['budget']==512]),
            pairs=control.metrics([r for r in answers if r['budget']==4096]),
            total=control.metrics(answers),
            identical={k:sum(r['sha256']==refs[k,r['name']]['sha256'] for r in answers)
                       for k in (32,64)},
            coding_min=[s['coding_min'] for s in stats[batch]],
            min_mib=min(s['min_mib'] for s in stats[batch]),
            max_c=max(s['max_c'] for s in stats[batch]),recall_s=recall.get(batch))
    return result


if __name__=='__main__':
    source = collect(Path(sys.argv[1])) if sys.argv[1:] else json.loads((ROOT/'comparison.json').read_text())
    print(json.dumps(report(**source),indent=2))
