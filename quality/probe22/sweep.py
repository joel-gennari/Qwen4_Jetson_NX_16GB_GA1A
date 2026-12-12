"""Exploratory extra screen on accepted patches only. Never expose original hidden cases."""
import argparse
import json
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from quality.probe22.cases import RULES
from quality.probe22.coverage import BANK, JOBS, targets, load, e, p, f, layout, report, recheck


def probes(task, rule):
    a, _, _, _, b = rule
    used = [args[0] for args,_ in task[2][-2]+task[2][-1]]
    xs = [list(x) for k in range(1,5) for x in product((-1,0,1),repeat=k) if list(x) not in used]
    return [([x],a(x)) for x in xs], [([n],b(n)) for n in range(41,61)]


def plan(rows, src):
    for row in rows:
        name, i = row['name'], row['part']
        if row['status']=='pass':
            continue
        task = BANK[name]
        fn, params, spec = task[2+i][:3]
        cases = probes(task,RULES[list(BANK).index(name)])[i]
        k = next(j for j,v in enumerate(row['checks']) if v!='pass')
        ids = [k, next((j for j,v in enumerate(row['checks']) if v=='pass'),int(k==0))]
        prompt = f.prompt(fn,params,spec,src[name][i],[cases[j] for j in ids],[row['checks'][j] for j in ids])
        yield dict(p.job(name,'rewrite',prompt,i),budget=512)


def run(root,out,stage):
    first = p.read(out/'first.jsonl')
    src = {}
    for initial,(r,text) in zip(first,load(root/'first',JOBS)):
        n = r['name']
        if initial['original_sha256']!=r['answer_sha256']:
            raise ValueError('First reply changed')
        if not targets(initial,4):
            src[n] = e.definitions(layout.normalize(text),BANK[n][2:4])
    if stage=='next':
        rows = []
        for task,rule in zip(BANK.values(),RULES):
            n = task[0]
            if n in src:
                for i,cases in enumerate(probes(task,rule)):
                    start = monotonic()
                    result = e.test(task[2+i][0],src[n][i],cases)
                    rows.append(dict(name=n,part=i,**result,grade_s=round(monotonic()-start,5)))
        e.save(out/'sweep.jsonl',rows)
        for job in plan(rows,src):
            print(json.dumps(job))
        return
    rows = p.read(out/'sweep.jsonl')
    requests = list(plan(rows,src))
    calls = [e.assess('projects',BANK[r['name']],r,a) for r,a in load(root/'sweep',requests)]
    results = []
    with TemporaryDirectory() as tmp:
        for n,code in src.items():
            changes = [(r,s) for r,s in calls if r['name']==n]
            if not changes:
                continue
            initial, = [r for r in first if r['name']==n]
            final = e.combine(BANK[n],initial,code,changes)
            start = monotonic()
            extra = probes(BANK[n],RULES[list(BANK).index(n)])
            retest = [e.test(fn[0],s,c) for fn,s,c in zip(BANK[n][2:4],code,extra)]
            duration = round(monotonic()-start,5)
            count = recheck(BANK[n],code,Path(tmp)/n) if report.solved(final) else 0
            results.append(dict(final,retest=retest,retest_s=duration,verified=count))
    e.save(out/'sweep_calls.jsonl',[r for r,_ in calls])
    e.save(out/'sweep_final.jsonl',results)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['next','finish'])
    parser.add_argument('--reviewed',type=Path,required=True)
    parser.add_argument('--out',type=Path,default=Path('results/2026-12-13/lab-22'))
    args = parser.parse_args()
    run(args.reviewed,args.out,args.stage)


def summarize(out):
    first, merged, screen, calls, finals = [p.read(out/(k+'.jsonl')) for k in
        ('first','combined','sweep','sweep_calls','sweep_final')]
    base = [r for r in merged if r['width']==4]
    if [(r['name'],r['part']) for r in screen]!=[(r['name'],i) for r in first if not targets(r,4) for i in range(2)]:
        raise ValueError('Screen selection')
    if [(r['name'],r['part']) for r in calls]!=[(r['name'],r['part']) for r in screen if r['status']!='pass']:
        raise ValueError('Retry selection')
    if [r['name'] for r in finals]!=list(dict.fromkeys(r['name'] for r in calls)):
        raise ValueError('Missing project')
    for r in calls+finals:
        report.validate(BANK[r['name']],r,True)
    for r in calls:
        if not (r['budget']==512 and r['observed'] and r['cached']==0 and r['route']=='edits' and r['limit']==1536):
            raise ValueError('Invalid controls')
    before = {r['name'] for r in base if report.solved(r)}
    after = before.difference(r['name'] for r in finals)
    for r in finals:
        if report.solved(r) and r['verified']==93 and all(t['status']=='pass' for t in r['retest']):
            after.add(r['name'])
    from quality.probe22.coverage import summary
    prior = summary(out)['4']
    grade = sum(r['grade_s']+r.get('retest_s',0) for r in screen+calls+finals)
    wall = sum(r['wall_s'] for r in calls)
    total = prior['total_s']+grade+wall
    return dict(checks=sum(len(r['checks']) for r in screen),accepted=len(screen)//2,
                additional_calls=len(calls),cutoffs=sum(r['finish']=='length' for r in calls),
                extra_grade_s=round(grade,5),extra_model_s=round(wall,4),total_s=round(total,4),
                gained=sorted(after-before),lost=sorted(before-after),solves=len(after),
                solves_hour=round(3600*len(after)/total,2))
