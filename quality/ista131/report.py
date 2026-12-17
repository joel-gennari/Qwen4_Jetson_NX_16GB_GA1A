"""Reconcile each stripped answer with its original grade. No code execution."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from jetson.ista99.report import guard, require
from quality.ista126.report import RESULTS
from quality.ista127.report import CONTROL, stats
from quality.ista131 import bundle


def data(path):
    return list(map(json.loads,path.read_text().splitlines()))


def originals():
    refs = []
    for n,stage in bundle.STAGES:
        root = RESULTS/f'2026-12-17/lab-{n}/repairs'
        rows = data(root/'1.jsonl')[2:]
        grades = json.loads((root/'grades.json').read_text())['ista']
        for row,grade in zip(rows,grades,strict=True):
            if row['arm']=='guided512':
                require(all(grade[k]==row[k] for k in ('name','arm','answer_sha256')),'Grade mismatch')
                refs.append((row,grade['solved']))
    require(len(refs)==len({r['name'] for r,_ in refs})==20,'Incomplete bank')
    for job,(old,_) in zip(bundle.tasks(),refs,strict=True):
        require(job['name']==old['name'] and sha256(job['prompt'].encode()).hexdigest()==old['prompt_sha256'],
                'Prompt mismatch')
    return refs


def breakdown(rows):
    counts = {key:[0,0] for key in ('reason','answer','unknown')}
    incomplete = []
    for r in rows:
        p = r['phases']
        if p is None:
            incomplete.append(r['name'])
            counts['unknown'][0] += r['proposed']
            counts['unknown'][1] += r['accepted']
            continue
        require(p.keys()==counts.keys() and
                all(len(v)==2 and all(type(x) is int for x in v) and 0<=v[1]<=v[0] and v[0]%4==0
                    for v in p.values()),'Invalid counters')
        for index,key in enumerate(('proposed','accepted')):
            require(sum(v[index] for v in p.values())==r[key],'Unmatched phase totals')
            for label,v in p.items():
                counts[label][index] += v[index]
    return dict(incomplete=incomplete,**{
        k:dict(proposed=n,accepted=a,accept_pct=round(100*a/n,3) if n else None)
        for k,(n,a) in counts.items()})


def compare(rows):
    past = data(CONTROL/'1.jsonl')
    require(len(rows)==22,'Missing requests')
    for r,old in zip(rows[:2],past[:2],strict=True):
        require(all(r[k]==v for k,v in old.items() if k!='seconds'),'Smoke failure')
    rows = rows[2:]
    changed, failures, passed = [], [], 0
    for r,(old,solved) in zip(rows,originals(),strict=True):
        require(all(r[k]==v for k,v in old.items() if k not in ('seconds','generated','answer_sha256','finish')),
                'Request or thinking mismatch')
        require(0<r['generation_ms']<=1000*r['seconds'] and 0<=r['accepted']<=r['proposed']
                and 0<r['generated']<=r['limit'] and r['proposed']%4==0,'Timing or proposal error')
        if any(r[k]!=old[k] for k in ('answer_sha256','generated','finish')):
            changed.append(old['name'])
        elif solved:
            passed += 1
        else:
            failures.append(old['name'])
    drafts = all(a[k]==b[k] for a,b in zip(rows[-6:],past[2:],strict=True) for k in ('proposed','accepted'))
    return dict(parity=not changed and drafts, matched=len(rows)-len(changed),
                changed=changed,verified_prior_solves=passed,prior_failures=failures,
                final_six_draft_match=drafts,diagnostic=stats(rows),bands=breakdown(rows))


def report(root):
    require(all((root/f).read_text().strip()=='0' for f in ('exit','1.exit')),'Incomplete recovery')
    base = root.parents[1]/'lab-130/ista130/pairs'
    for name,pin in [('cuda.txt',bundle.PINS['ista129']),('qualification.txt',bundle.ENGINE)]:
        require(sha256((base/name).read_bytes()).hexdigest()==pin,'Different library')
    expected = json.loads((base/'1.json').read_text())
    expected['mode'] = 'tuned'
    del expected['startup_s']
    cfg = json.loads((root/'1.json').read_text())
    startup = cfg.pop('startup_s')
    counts = json.loads((root/'1.hits').read_text())
    require(cfg==expected and 0<startup<181 and 0<counts['hits']<=counts['tries'] and counts['rows']==4,
            'Unexpected dispatch')
    return dict(guard=guard(root/'1.csv'),verify=guard(root/'verify.csv'),startup_s=startup,
                dispatch=counts,**compare(data(root/'1.jsonl')))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
