"""Secondary 256-token replay of all archived Round 19 Short corrections."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from quality.budget21 import workflow as w
from quality.round19 import evaluate as e, prepare as p, reason_trial as old, report
from quality.round19.reasoning_extra import EXTRA

BASE = p.ROOT/'reasoning'


def jobs(archive):
    if not (BASE/'first.jsonl').is_file():
        raise ValueError('Missing original grades')
    prompts, _ = old.plan('reasoning',archive)
    recorded = p.read(BASE/'next.jsonl')
    if (len(prompts)!=len(recorded) or len(prompts)!=12
            or any(e.digest(j['text'])!=r['prompt_sha256'] for j,r in zip(prompts,recorded))):
        raise ValueError('Original prompt mismatch')
    return [dict(j,budget=256) for j in prompts]


def verify(rows):
    control = p.read(BASE/'next.jsonl')
    if len(rows)!=len(control) or len(control)!=12:
        raise ValueError('Missing correction')
    for r,c in zip(rows,control):
        if (not r['observed'] or r['budget']!=256 or r['limit']!=1536 or r['route']!='edits'
                or r['cached']!=0 or not 0<r['wall_s']<=90 or not 0<r['tokens']<=1536
                or r['finish'] not in ('stop','length') or any(r[k]!=c[k] for k in
                    ('name','part','arm','prompt_sha256','prompt_tokens','limit','route','cached','observed'))):
            raise ValueError('Unmatched replay')


def finish(root,out):
    archive = root/'archive'
    data = w.load(root/'history',jobs(archive))
    verify([r for r,_ in data])
    merged, retry, verified = [], [], []
    first = p.read(BASE/'first.jsonl')
    with TemporaryDirectory() as tmp:
        for (task,_,text), row in zip(old.originals('reasoning',archive),first):
            name = task[0]
            if e.digest(text)!=row['answer_sha256'] or name!=row['name']:
                raise ValueError('First attempt mismatch')
            src = e.definitions(text,task[2:4]) if row['finish']=='stop' else [None,None]
            changes = [e.assess('projects',task,r,a) for r,a in data if r['name']==name]
            if changes:
                retry.extend(r for r,_ in changes)
                row = e.combine(task,row,src,changes)
                merged.append(row)
            if report.solved(row):
                count = w.recheck(task,src,Path(tmp)/name)
                caller = (*task[4][:2], EXTRA[name], [])
                checks = e.pipeline((*task[:4],caller),src)['checks']
                verified.append(dict(name=name,checks=count,extra=checks))
    e.save(out/'history256.jsonl',retry)
    e.save(out/'merged256.jsonl',merged)
    e.save(out/'checked256.jsonl',verified)


def summary(out):
    initial = p.read(BASE/'first.jsonl')
    tasks = {t[0]:t for t in old.tasks('reasoning')}
    solved = {}
    results = {}
    for label,folder,names in [('512',BASE,('next','combined')),('256',out,('history256','merged256'))]:
        calls,merged = [p.read(folder/(k+'.jsonl')) for k in names]
        if label=='256':
            verify(calls)
        if [r['name'] for r in merged]!=[r['name'] for r in initial if w.targets(r)]:
            raise ValueError('Changed eligibility')
        policy = {r['name']:(r,[r]) for r in initial}
        results['first'] = report.summarize(policy)
        for row in merged:
            n = row['name']
            changes = [r for r in calls if r['name']==n]
            report.validate(tasks[n],row,True)
            original = policy[n][0]
            parts = original['results'][:2]
            for r in changes:
                report.validate(tasks[n],r,True)
                parts[r['part']] = r['results'][0]
            if row['results'][:2]!=parts:
                raise ValueError('Module mismatch')
            policy[n] = row,[original]+changes+[row]
        solved[label] = {n for n,(r,_) in policy.items() if report.solved(r)}
        item = results[label] = report.summarize(policy)
        extra = item['solves']-results['first']['solves']
        item['seconds_per_extra'] = round((item['total_s']-results['first']['total_s'])/extra,2) if extra>0 else None
        item['retry_tokens_s'] = round(1000*sum(r['tokens'] for r in calls)/sum(r['generation_ms'] for r in calls),2)
    verified = p.read(out/'checked256.jsonl')
    if {r['name'] for r in verified}!=solved['256']:
        raise ValueError('Missing file check')
    results['extra_failures'] = [r['name'] for r in verified if r['extra']!=['pass']*len(EXTRA[r['name']])]
    results['lost_vs_512'] = sorted(solved['512']-solved['256'])
    results['gained_vs_512'] = sorted(solved['256']-solved['512'])
    # Post hoc cost of retrying original reports at 512 where 256 still failed.
    # This is valid only if the affected modules exactly match the archived calls.
    failed = {(r['name'],i) for r in merged for i in w.targets(r)}
    tickets = {n for n,_ in failed}
    again = [r for r in p.read(BASE/'next.jsonl') if r['name'] in tickets]
    if {(r['name'],r['part']) for r in again}!=failed:
        raise ValueError('Archive cannot replay this fallback')
    repairs = [r for r in p.read(BASE/'combined.jsonl') if r['name'] in tickets]
    results['estimated_fallback'] = dict(
        extra_calls=len(again), solves=results['256']['solves']+sum(report.solved(r) for r in repairs),
        seconds=round(results['256']['total_s']+sum(r.get('wall_s',0)+r['grade_s'] for r in again+repairs),3))
    return results


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['jobs','finish','report'])
    parser.add_argument('--root',type=Path)
    parser.add_argument('--reviewed',action='store_true')
    parser.add_argument('--out',type=Path,default=Path('results/2026-12-13/lab-21'))
    args = parser.parse_args()
    if args.stage!='report' and not args.root:
        parser.error('Provide private input root')
    if args.stage=='jobs':
        for job in jobs(args.root/'archive'):
            print(json.dumps(job))
    else:
        if args.stage=='finish':
            if not args.reviewed:
                parser.error('Review answers and confirm with --reviewed')
            finish(args.root,args.out)
        print(json.dumps(summary(args.out),indent=2))
