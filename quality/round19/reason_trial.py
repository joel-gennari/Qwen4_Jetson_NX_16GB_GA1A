"""Short reasoning on the same public failure reports, using separate evidence paths."""
import argparse
import json
from pathlib import Path

from quality.round19 import evaluate as e, feedback_trial as f, prepare as p, report

BANK = f.tasks


def tasks(label):
    if label == 'short_dev':
        return BANK('feedback')
    if label == 'reasoning':
        from quality.round19.reasoning import TASKS
        return TASKS
    return BANK(label)


def originals(label, root):
    if label == 'short_dev':
        yield from f.original('feedback',root)
        return
    path = root/'lab-19-reasoning-first'
    probe,*rows = p.read(path/'rows.jsonl')
    if probe['context']!=32768 or probe['presence_penalty']!=1.5 or not probe['distinct_controls']:
        raise ValueError('Server settings')
    answers = p.read(path/'answers.private')
    bank = tasks(label)
    e.verify(f.original_jobs(bank),rows)
    if len(answers)!=len(rows):
        raise ValueError('Missing first replies')
    for t,r,a in zip(bank,rows,answers):
        if e.digest(a)!=r['answer_sha256']:
            raise ValueError('Mismatched answer')
        yield t,r,f.layout.normalize(a)


def plan(label, root):
    folder = p.ROOT/label
    folder.mkdir(parents=True,exist_ok=True)
    if not (folder/'first.jsonl').exists():
        if label=='short_dev':
            first = p.read(p.ROOT/'feedback'/'first.jsonl')
        else:
            first = []
            for t,r,text in originals(label,root):
                row,_ = e.assess('projects',t,dict(r,answer_sha256=e.digest(text)),text)
                row['original_sha256'] = r['answer_sha256']
                first.append(row)
        e.save(folder/'first.jsonl',first)
    first = p.read(folder/'first.jsonl')
    e.verify(f.original_jobs(tasks(label)),first)
    jobs, sources = [], {}
    for (task,r,text), row in zip(originals(label,root),first):
        if e.digest(text)!=row['answer_sha256']:
            raise ValueError('First attempt changed')
        if report.accepted(row):
            continue
        name = task[0]
        src = e.definitions(text,task[2:4]) if r['finish']=='stop' else [None,None]
        sources[name] = src
        for i in [j for j in (0,1) if not p.public(row['results'][j])] or [0,1]:
            fn,params,spec,broken,examples,_ = task[i+2]
            code = src[i] or f'def {fn}({params}):\n    return {broken}'
            outcomes = row['results'][i]['checks'][:2] if src[i] else ['replacement required']*2
            jobs.append(p.job(name,'rewrite',f.prompt(fn,params,spec,code,examples,outcomes),i))
    return jobs,sources


def finish(label,root):
    folder = p.ROOT/label
    jobs,sources = plan(label,root)
    path = root/f'lab-19-{label}-next'
    probe,*rows = p.read(path/'rows.jsonl')
    if probe['context']!=32768 or probe['presence_penalty']!=1.5 or not probe['distinct_controls']:
        raise ValueError('Server settings')
    answers = p.read(path/'answers.private')
    if len(answers)!=len(jobs) or len(rows)!=len(jobs):
        raise ValueError('Missing replies')
    bank = {t[0]:t for t in tasks(label)}
    pairs = []
    for j,r,a in zip(jobs,rows,answers):
        if not (r['observed'] and r['limit']==1536 and r['prompt_sha256']==e.digest(j['text'])
                and all(r[k]==j[k] for k in ('name','arm','part')) and 0<r['wall_s']<=90
                and r['cached']==0 and r['route']=='edits' and r['finish'] in ('stop','length')
                and 0<=r['tokens']<=1536):
            raise ValueError('Invalid Short request')
        pairs.append(e.assess('projects',bank[r['name']],r,a))
    combined = []
    for first in p.read(folder/'first.jsonl'):
        n = first['name']
        if n in sources:
            changes = [(r,s) for r,s in pairs if r['name']==n]
            combined.append(e.combine(bank[n],first,sources[n],changes))
    e.save(folder/'next.jsonl',[r for r,_ in pairs])
    e.save(folder/'combined.jsonl',combined)


def summary(label):
    original = f.tasks
    try:
        f.tasks = tasks
        result = f.summary(label)
    finally:
        f.tasks = original
    a,b = result['first'],result['correction']
    result['numeric_gate'] = (len(result['gains'])>=2 and bool(result['behavioral_candidates'])
                              and not result['losses'] and b['cutoffs']<=a['cutoffs']
                              and b['total_s']<=4*a['total_s'])
    if label=='short_dev':
        result['numeric_gate'] &= b['solves']>f.summary('feedback')['correction']['solves']
        old = p.read(p.ROOT/'feedback'/'next.jsonl')
        new = p.read(p.ROOT/label/'next.jsonl')
        if [r['prompt_sha256'] for r in old]!=[r['prompt_sha256'] for r in new]:
            raise ValueError('Short prompt changed')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage',choices=['first','next','finish','report'])
    parser.add_argument('--label',default='reasoning',choices=['short_dev','reasoning'])
    parser.add_argument('--reviewed-root',type=Path)
    parser.add_argument('--output',type=Path)
    args = parser.parse_args()
    if args.stage=='first':
        e.save(args.output,f.original_jobs(tasks(args.label)))
    elif args.stage=='next':
        e.save(args.output,plan(args.label,args.reviewed_root)[0])
    else:
        if args.stage=='finish':
            finish(args.label,args.reviewed_root)
        print(json.dumps(summary(args.label),indent=2))
