"""Run from the Mac checkout. Review every final function before either grading stage."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from quality.budget21.workflow import load, recheck
from quality.probe22.cases import TASKS
from quality.round19 import evaluate as e, feedback_trial as f, layout, prepare as p, report

BANK = {t[0]: t for t in TASKS}
JOBS = f.original_jobs(TASKS)


def targets(row, width):
    a, b, caller = row['results']
    bad = [i for i, part in enumerate((a,b)) if part['checks'][:width] != ['pass']*width]
    return bad or ([] if p.public(caller) else [0,1])


def pair(checks):
    if checks[:2] == ['pass']*2:
        for i in (2,3):
            if i < len(checks) and checks[i] != 'pass':
                return [0,i]
    return [0,1]


def jobs(first, sources):
    for row in first:
        name = row['name']
        for i in sorted(set(targets(row,2)+targets(row,4))):
            fn, params, spec, broken, cases, _ = BANK[name][2+i]
            src = sources[name][i]
            checks = row['results'][i]['checks'][:4] if src else ['replacement required']*2
            # When the caller alone triggers both replacements, keep feedback fixed.
            indices = [0,1] if i in targets(row,2) else pair(checks)
            prompt = f.prompt(fn, params, spec, src or f'def {fn}({params}):\n    return {broken}',
                              [cases[k] for k in indices], [checks[k] for k in indices])
            yield dict(p.job(name,'rewrite',prompt,i), budget=512)


def grade(root, out, stage):
    data = load(root/'first', JOBS)
    e.verify(JOBS, [r for r,_ in data])
    sources = {}
    first = [] if stage=='next' else p.read(out/'first.jsonl')
    for i,(raw, answer) in enumerate(data):
        name = raw['name']
        text = layout.normalize(answer)
        task = BANK[name]
        if stage=='next':
            row, src = e.assess('projects',task,dict(raw,answer_sha256=e.digest(text)),text)
            first.append(dict(row,original_sha256=raw['answer_sha256']))
        else:
            if first[i]['answer_sha256'] != e.digest(text) or first[i]['original_sha256'] != raw['answer_sha256']:
                raise ValueError('First answer changed')
            src = e.definitions(text,task[2:4]) if raw['finish']=='stop' else [None,None]
        sources[name] = src
    plan = list(jobs(first,sources))
    if stage=='next':
        e.save(out/'first.jsonl',first)
        for job in plan:
            print(json.dumps(job))
        return
    calls = [e.assess('projects',BANK[r['name']],r,a) for r,a in load(root/'next',plan)]
    merged = []
    with TemporaryDirectory() as tmp:
        for width in (2,4):
            for initial in first:
                name = initial['name']
                src = sources[name].copy()
                changes = [(r,s) for r,s in calls if r['name']==name and r['part'] in targets(initial,width)]
                final = e.combine(BANK[name],initial,src,changes) if changes else initial
                count = recheck(BANK[name],src,Path(tmp)/f'{width}-{name}') if report.solved(final) else 0
                merged.append(dict(final,width=width,verified=count))
    e.save(out/'next.jsonl',[r for r,_ in calls])
    e.save(out/'combined.jsonl',merged)


def summary(out):
    first, calls, merged = [p.read(out/(k+'.jsonl')) for k in ('first','next','combined')]
    e.verify(JOBS,first)
    for r in first+calls+merged:
        report.validate(BANK[r['name']],r,True)
    expected = [(r['name'],i) for r in first for i in sorted(set(targets(r,2)+targets(r,4)))]
    if [(r['name'],r['part']) for r in calls]!=expected or len(merged)!=2*len(first):
        raise ValueError('Wrong schedule')
    for r in calls:
        if (r['arm']!='rewrite' or r['budget']!=512 or r['limit']!=1536 or not r['observed']
                or r['route']!='edits' or r['cached'] or r['finish'] not in ('length','stop')
                or not 0<r['wall_s']<=90 or not 0<r['tokens']<=1536):
            raise ValueError('Wrong controls')
    result = dict(first=report.summarize({r['name']:(r,[r]) for r in first}))
    wins = {}
    for width in (2,4):
        policy = {}
        redundant = 0
        for initial in first:
            n = initial['name']
            final, = [r for r in merged if r['name']==n and r['width']==width]
            parts = initial['results'][:2]
            attempts = [initial]
            for i in targets(initial,width):
                call, = [r for r in calls if r['name']==n and r['part']==i]
                redundant += parts[i]['status']=='pass'
                parts[i] = call['results'][0]
                attempts.append(call)
            if len(attempts)>1:
                attempts.append(final)
            elif final['results']!=initial['results']:
                raise ValueError('Changed unflagged project')
            if parts!=final['results'][:2] or final['verified']!=(93 if report.solved(final) else 0):
                raise ValueError('Replacement or verification mismatch')
            policy[n] = final, attempts
        item = report.summarize(policy)
        item['missed_initial'] = [r['name'] for r in first if not targets(r,width) and not report.solved(r)]
        item['unnecessary_calls'] = redundant
        item['flagged'] = [n for n,(r,_) in policy.items() if targets(r,width)]
        item['false_passes'] = [n for n,(r,_) in policy.items() if not targets(r,width) and not report.solved(r)]
        wins[width] = {n for n,(r,_) in policy.items() if report.solved(r)}
        result[str(width)] = item
    result.update(gained=sorted(wins[4]-wins[2]),lost=sorted(wins[2]-wins[4]))
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['first','next','finish','report'])
    parser.add_argument('--reviewed',type=Path)
    parser.add_argument('--out',type=Path,default=Path('results/2026-12-13/lab-22'))
    args = parser.parse_args()
    if args.stage=='first':
        for job in JOBS:
            print(json.dumps(job))
    elif args.stage!='report':
        if not args.reviewed:
            parser.error('Review final functions before supplying --reviewed')
        args.out.mkdir(parents=True,exist_ok=True)
        grade(args.reviewed,args.out,args.stage)
    if args.stage in ('report','finish'):
        print(json.dumps(summary(args.out),indent=2))
