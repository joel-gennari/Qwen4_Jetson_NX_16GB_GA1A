"""Recompute the six paired regressions and near-limit probes from reviewed receipts."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from jetson.ista134.bundle import traded
from jetson.ista143.screen import flags


def require(test, label):
    if not test:
        raise ValueError(label)


def allocations(lines, cache, k):
    expected = [340, 85] if cache == 'q8_0' else [640, 160]
    actual = []
    for line in lines:
        hit = re.search(r'llama_kv_cache: size = +([\d.]+) MiB \( *(\d+) cells, +10 layers,', line)
        if hit:
            require(int(hit[2]) == k*1024 and f'K ({cache})' in line and f'V ({cache})' in line, 'KV type')
            actual.append(float(hit[1]))
    require(actual == [round(v*k/32,2) for v in expected], 'KV allocation')
    return sum(actual)


def receipt(folder):
    return dict(rows=[json.loads(line) for line in (folder/'events').read_text().splitlines()],
                grades=json.loads((folder/'grades.json').read_text()),
                buffers=[line.split(' I ')[-1] for line in (folder/'allocations.txt').read_text().splitlines()])


def summarize(rows, grades, buffers):
    start, *requests, stats, restored = rows
    cache, k = start['cache'], start['k']
    flags(cache,k)
    require(len(requests)==9 and restored=={'restored':True}, 'Incomplete trial')
    require(stats['routes']==stats['coding']==10 and stats['four_rows'] and stats['graph_hits']>0,'Dispatch')
    require(stats['min_mib']>=1300 and stats['max_c']<75, 'Guard')
    mib = allocations(buffers,cache,k)
    batch = start.get('batch',512)
    require(batch in (256,512), 'Batch')
    solves = []
    repairs = requests[:6]
    for job,row,grade in zip(traded(),repairs,grades,strict=True):
        require(job['name']==row['name']==grade['name'] and row['sha256']==grade['sha256'],'Grade binding')
        require(row['cached']==0 and row['tokens']<=2048, 'Cold repair')
        if grade['solved']:
            require(row['finish']=='stop','Cutoff')
            solves.append(row['name'])
    for row,kind,code in zip(requests[6:],('fresh','edit','repeat'),('BLUE','GOLD','GOLD'),strict=True):
        require(row['kind']==kind and row['match'] and row['finish']=='stop'
                and row['sha256']==sha256(('RED JADE '+code).encode()).hexdigest(),'Recall')
        require(1032<=k*1024-row['tokens']<=1072 and
                (row['cached']==0 if kind=='fresh' else row['cached']>=row['tokens']-512),'Reuse')
    return dict(cache=cache,k=k,batch=batch,mib=mib,min_mib=stats['min_mib'],max_c=stats['max_c'],
                solves=solves,seconds=round(sum(r['seconds'] for r in repairs),3),
                tps=round(1000*sum(r['generated'] for r in repairs)/sum(r['gen_ms'] for r in repairs),2),
                recall_s=[r['seconds'] for r in requests[6:]])


def report(receipts):
    baseline = None
    for data in receipts:
        result = summarize(**data)
        if baseline is None:
            require(result['cache']=='f16' and result['k']==32,'Control first')
            baseline = set(result['solves'])
        result['lost'] = sorted(baseline.difference(result['solves']))
        yield result


if __name__=='__main__':
    if sys.argv[1:]:
        for folder in sys.argv[1:]:
            print(json.dumps(summarize(**receipt(Path(folder)))))
    else:
        path = Path(__file__).parents[2]/'results/2026-12-20/lab-143/screens.json'
        for result in report(json.loads(path.read_text())):
            print(json.dumps(result))
