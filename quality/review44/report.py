"""Aggregate only anonymous counters from the four approved synthetic checks."""
import csv
import json
from pathlib import Path
import sys

OUT = Path('results/2026-12-13/lab-44')
BUGS = {'js','sql','css','ts'}
NAME = ['js','sql','css','rust','ts','go']


def read(root,kind):
    with (root/'guard.csv').open() as stream:
        samples = list(csv.DictReader(stream))
    peak = max(float(row['max_C']) for row in samples)
    free = min(int(row['available_MiB']) for row in samples)
    if peak>=75 or free<1200:
        raise ValueError('Guard threshold')
    rows = list(map(json.loads,(root/'rows.jsonl').read_text().splitlines()))
    if kind=='interrupt':
        expected = [(stage,i+1) for stage in ('prompt','generation') for i in range(3)]
        if [(r['phase'],r['pair']) for r in rows]!=expected:
            raise ValueError('Missing pair')
        keys = {'phase','pair','idle_s','first_s','control_s','extra_s'}
    else:
        if [r['name'] for r in rows]!=(NAME[:2] if kind=='diagnose' else NAME):
            raise ValueError('Missing case')
        keys = {'name','state','seconds','calls'}
        if kind!='diagnose':
            keys.update(['local','complete','findings','omitted'])
    if any(set(r)!=keys for r in rows):
        raise ValueError('Unexpected fields')
    return dict(max_C=peak,min_MiB=free,samples=len(samples),rows=rows)


def summary(data):
    result = dict(max_C=max(r['max_C'] for r in data.values()),
                  min_MiB=min(r['min_MiB'] for r in data.values()))
    for phase in ('prompt','generation'):
        times = [r['extra_s'] for r in data['interrupt']['rows'] if r['phase']==phase]
        result[phase] = dict(min_s=min(times),max_s=max(times),within_one_second=sum(t<=1 for t in times))
    for arm in ('review','replay'):
        rows = data[arm]['rows']
        if [r['name'] for r in rows]!=NAME:
            raise ValueError('Incomplete results')
        flagged = {r['name'] for r in rows if r['state']=='finding'}
        result[arm] = dict(flagged_faults=sorted(BUGS&flagged),flagged_controls=sorted(flagged-BUGS),
                           local_flags=sum(r['local'] for r in rows),calls=sum(r['calls'] for r in rows),
                           incomplete_calls=sum(r['calls']-r['complete'] for r in rows),
                           unavailable=sum(r['state']=='unavailable' for r in rows),
                           seconds=round(sum(r['seconds'] for r in rows),2))
    return result


if __name__=='__main__':
    if len(sys.argv)==5:
        data = {k:read(Path(path),k) for k,path in zip(('interrupt','review','diagnose','replay'),sys.argv[1:])}
        (OUT/'runs.json').write_text(json.dumps(data,indent=2)+'\n')
    else:
        data = json.loads((OUT/'runs.json').read_text())
    print(json.dumps(summary(data),indent=2))
