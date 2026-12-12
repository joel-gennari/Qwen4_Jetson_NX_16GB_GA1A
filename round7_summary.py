"""Summarize only completed round-seven trials. Preserve all cutoffs and mismatches."""
from pathlib import Path
import csv
import json
from statistics import median
import sys

def read(f):
    return [json.loads(line) for line in f.read_text().splitlines()]

def summarize(root):
    ref=root.parent/'lab-06/live'
    print('trial','suite','total','matched','stops','tokens','median_tps','pooled_tps','wall_s','wall_tps','peak_C','min_MiB',sep='\t')
    for path in [ref,*sorted(d for d in root.iterdir() if d.is_dir())]:
        if not (path/'exit').is_file() or (path/'exit').read_text().strip()!='0':
            continue
        for suite in ['code','sustained']:
            if not (path/(suite+'.jsonl')).is_file():
                continue
            a=read(path/(suite+'.jsonl'))
            b=read(ref/(suite+'.jsonl'))
            if [r['case'] for r in a]!=[r['case'] for r in b]:
                raise ValueError('Partial or reordered workload')
            if suite=='code' and any(r['route']!=s['expected_route'] for r,s in zip(a,b)):
                raise ValueError('Unexpected route')
            samples=path.with_suffix('.csv')
            if path.name=='live' and suite=='sustained' and (path.parent/'sustained.csv').exists():
                samples=path.parent/'sustained.csv'
            with samples.open() as f:
                temps=list(csv.DictReader(f))
            for name in (['coding','edits'] if suite=='code' else ['sustained']):
                rows=[(x,y) for x,y in zip(a,b) if x.get('route','sustained')==name]
                timings=[x['timings'] for x,y in rows]
                tokens=sum(t['predicted_n'] for t in timings)
                sec=sum(t['predicted_ms'] for t in timings)/1000
                wall=sum(x['total_s'] for x,y in rows)
                rates=[median(t['predicted_per_second'] for t in timings),tokens/sec,wall,tokens/wall]
                print(path.relative_to(root.parent),name,len(rows),
                      sum(x['answer']==y['answer'] for x,y in rows),sum(x['finish']=='stop' for x,y in rows),
                      tokens,*(f'{v:.2f}' for v in rates),max(float(t['max_C']) for t in temps),
                      min(int(t['available_MiB']) for t in temps),sep='\t')

if __name__=='__main__':
    summarize(Path(sys.argv[1]))
