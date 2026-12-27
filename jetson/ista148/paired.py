"""Audit incomplete timing screens separately from full benchmark results."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from jetson.ista143.report import require
from jetson.ista146.report import allocations
from jetson.ista148.report import ROOT
from jetson.ista148.timing import TASKS, ORDER


def check(rows, buffers, status, checkpoints, batches):
    reference = json.loads((ROOT/'256.json').read_text())
    ref = {r['name']:r for r in reference['rows'] if 'name' in r}
    stream = iter(rows)
    metrics = []
    for b in batches:
        def read():
            row = next(stream)
            require(row['block']==0 and row['batch']==b,'Order')
            require(row.get('checkpoints',2)==checkpoints,'Setting')
            return row
        lines = buffers['pilot-128' if b==128 else f'0-{b}']
        allocations(lines,128,b,'q8_0','q8_0')
        require(any(f'context checkpoints enabled, max = {checkpoints},' in text for text in lines),'Checkpoints')
        same = True
        for name in TASKS:
            row = read()
            require(row['name']==name and row['finish']=='stop' and not row['cached'],'Cold requests')
            require(row['tokens']==ref[name]['tokens'] and row['accepted']>0 and row['gen_ms']>0,'Draft')
            same &= all(row[k]==ref[name][k] for k in ('sha256','generated'))
        row = read()
        require(row['name']=='recall' and row['sha256']==sha256(b'RED JADE BLUE').hexdigest()
                and row['finish']=='stop' and row['cached']==0,'Cold recall')
        require(row['tokens']==19189 and row['prompt_ms']>0,'Prompt length')
        summary = read()
        require(summary['routes']==summary['coding']==len(TASKS)+2 and summary['four_rows']
                and summary['graph_hits']>0 and summary['min_mib']>=1200 and summary['max_c']<75
                and summary['cuda_mib']==[9747.55,400.71],'Engine')
        metrics.append(dict(batch=b,checkpoints=checkpoints,identical=same,
                            prompt_s=row['prompt_ms']/1000,min_mib=summary['min_mib']))
    require(list(stream)==[dict(restored=True)],'Restoration')
    require(all(m['min_mib']>=1300 for m in metrics[:-1]),'Continued after guard')
    require(status==int(metrics[-1]['min_mib']<1300),'Exit status')
    return metrics


def coding(rows,buffers):
    reference = json.loads((ROOT/'256.json').read_text())
    ref = {r['name']:r for r in reference['rows'] if 'name' in r}
    stream = iter(rows)
    requests = {256:[],288:[]}
    resources = {256:[],288:[]}
    for i,order in enumerate(ORDER):
        for b in order:
            def read():
                row = next(stream)
                require((row['block'],row['batch'],row['checkpoints'])==(i,b,2),'Order')
                return row
            lines = buffers[f'{i}-{b}']
            allocations(lines,128,b,'q8_0','q8_0')
            require(any('context checkpoints enabled, max = 2,' in t for t in lines),'Checkpoints')
            for name in TASKS:
                row = read()
                require(row['name']==name and row['cached']==0 and row['finish']=='stop','Delivery')
                require(all(row[k]==ref[name][k] for k in ('tokens','generated','sha256')),'Match')
                require(0<row['accepted']<=row['proposed'] and row['gen_ms']>0,'Draft')
                requests[b].append(row)
            end = read()
            require(end['routes']==end['coding']==len(TASKS)+1 and end['four_rows']
                    and end['graph_hits']>0 and end['cuda_mib']==[9747.55,400.71],'Dispatch')
            require(end['min_mib']>=1300 and end['max_c']<75,'Guard')
            resources[b].append(end)
    require(list(stream)==[dict(restored=True)],'Restoration')
    results = {}
    for b,items in requests.items():
        n = sum(r['generated'] for r in items)
        results[b] = dict(generated=n,tps=1000*n/sum(r['gen_ms'] for r in items),
                          seconds=sum(r['seconds'] for r in items),
                          min_mib=min(r['min_mib'] for r in resources[b]),
                          max_c=max(r['max_c'] for r in resources[b]))
    return results


def collect(folder, name, status=None, checkpoints=None, batches=None):
    rows = [json.loads(line) for line in (folder/'raw').read_text().splitlines()]
    buffers = {}
    for line in (folder/'buffers').read_text().splitlines():
        work,text = line.split(':',1)
        buffers.setdefault(work,[]).append(text.split(' I ')[-1])
    data = dict(rows=rows,buffers=buffers)
    if name=='coding':
        print(coding(**data))
    else:
        data.update(status=status,checkpoints=checkpoints,batches=batches)
        print(check(**data))
    with (ROOT/f'{name}.json').open('x') as stream:
        json.dump(data,stream,indent=2)
        stream.write('\n')


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[2]=='coding':
        collect(Path(sys.argv[1]),'coding')
    elif len(sys.argv)>1:
        collect(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]),int(sys.argv[4]),list(map(int,sys.argv[5:])))
    else:
        for path in sorted(ROOT.glob('guard*.json')):
            print(path.stem,check(**json.loads(path.read_text())))
        print(coding(**json.loads((ROOT/'coding.json').read_text())))
