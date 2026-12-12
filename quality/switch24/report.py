"""Summarize only complete, passing fixed-response transport checks."""
import argparse
import csv
import json
from pathlib import Path
from quality.switch24.client import SCHEDULE


def collect(folder,lab):
    if (folder/'exit').read_text().strip()!='0':
        raise ValueError('Failed dispatch or restoration')
    with (folder/'guard.csv').open() as f:
        samples=list(csv.DictReader(f))
    rows=[json.loads(line) for line in (folder/'rows.jsonl').read_text().splitlines()]
    status=rows.pop()
    return dict(status,rows=[r for r in rows if 'tag' in r],invalid=[r for r in rows if 'invalid' in r],
                load_s=int((folder/'load').read_text()) if lab else None,
                peak_C=max(float(s['max_C']) for s in samples),
                min_MiB=min(int(s['available_MiB']) for s in samples))


def summarize(data):
    result={}
    for label in ('stock','private'):
        d=data[label]
        lab=label=='private'
        if (d['lab']!=lab or not d['same_process'] or d['health']!='ok' or d['context']!=32768 or
                d['peak_C']>=75 or d['min_MiB']<1200):
            raise ValueError('Run controls')
        if [r['invalid'] for r in d['invalid']]!=([-1,5,1.5,False,'1',None] if lab else []):
            raise ValueError('Missing negative checks')
        if any(r['http']!=400 for r in d['invalid']):
            raise ValueError('Invalid input handling')
        expected=[('warmup',0,None)]+[('pair',i,n) for i,n in SCHEDULE]
        if lab:
            expected.extend(('width',0,n) for n in (1,2,3,4))
        expected.append(('return',1,None))
        if [(r['tag'],r['case'],r['depth']) for r in d['rows']]!=expected:
            raise ValueError('Schedule')
        for r in d['rows']:
            if (r['verdict']!='pass' or r['finish']!='stop' or r['cached'] or not 0<r['generated']<=80 or
                    r['route']!=('edits' if r['case']==1 else 'coding') or not 0<=r['accepted']<=r['proposed'] or
                    r['wall_s']<=0 or r['generation_ms']<=0):
                raise ValueError('Answer, routing or timing check')
            if lab and r['depth']==0:
                if any(r[k] for k in ('rounds','peak','proposed','accepted')):
                    raise ValueError('Unexpected draft activity')
            elif not r['proposed']:
                raise ValueError('Missing positive control')
            if lab and r['tag']=='width' and r['peak']!=r['depth']:
                raise ValueError('Unexpected proposal width')
        result[label]={}
        for n,name in [(None,'default'),(0,'disable')]:
            rows=[r for r in d['rows'] if r['tag']=='pair' and r['depth']==n]
            result[label][name]=dict(proposed=[r['proposed'] for r in rows],accepted=[r['accepted'] for r in rows],
                                     tokens=sum(r['generated'] for r in rows),
                                     tps=round(1000*sum(r['generated'] for r in rows)/sum(r['generation_ms'] for r in rows),2),
                                     wall_s=round(sum(r['wall_s'] for r in rows),4))
    for i in range(3):
        paired=[r for d in data.values() for r in d['rows'] if r['tag']=='pair' and r['case']==i]
        if len({(r['digest'],r['prompt_tokens']) for r in paired})!=1:
            raise ValueError('Unmatched response or prompt length')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('records',type=Path)
    parser.add_argument('--collect',type=Path)
    args=parser.parse_args()
    if args.collect:
        data={k:collect(args.collect/k,k=='private') for k in ('stock','private')}
        summarize(data)
        with args.records.open('x') as f:
            print(json.dumps(data,indent=2),file=f)
    print(json.dumps(summarize(json.loads(args.records.read_text())),indent=2))
