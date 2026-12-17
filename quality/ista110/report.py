"""Bind reviewed responses to their receipts, then rescore public counts offline."""
from collections import Counter
from pathlib import Path
import argparse
import json
import re

from ista.check import LAB
from jetson.ista99.report import guard
from quality.ista108.report import check_job
from quality.ista110.bundle import verified
from quality.ista110.plan import digest, schedule
from quality.repair62.evaluate import check
from quality.response_format import function

MODELS = ('gaia','ista')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def arm(root, i, jobs):
    require((root/f'{i}.exit').read_text().strip()=='0','Incomplete load')
    cfg = json.loads((root/f'{i}.json').read_text())
    ref = json.loads((LAB.parent/f'lab-108/compare/{i}.json').read_text())
    del ref['startup_s']
    started = cfg.pop('startup_s')
    require(cfg==ref and 0 < started <= 181, 'Unexpected runtime or dispatch')
    rows = list(map(json.loads,(root/f'{i}.jsonl').read_text().splitlines()))
    for r,b in zip(rows[:2],(0,512),strict=True):
        require(r['kind']=='smoke' and r['finish']=='stop' and r['value']=='7'
                and r['budget']==b and r['thought']==bool(b),'Smoke failure')
    for r,job in zip(rows[2:],jobs,strict=True):
        require(re.fullmatch('[0-9a-f]{64}',r['answer_sha256']) and
                set(r)=={'name','arm','budget','kind','limit','route','cache','seconds','input',
                         'thought','generated','finish','prompt_sha256','answer_sha256'},'Unexpected receipt')
        check_job(job, dict(r,value=None))
    return rows[2:], dict(startup_s=started,guard=guard(root/f'{i}.csv'))


def answers(root, private, i, jobs):
    rows,_ = arm(root,i,jobs)
    proposals = (private/f'{i}.private').read_text().splitlines()
    for r,raw in zip(rows,proposals,strict=True):
        name,variant,answer = json.loads(raw)
        require((r['name'],r['arm'],r['answer_sha256'])==(name,variant,digest(answer)),
                'Private output mismatch')
        yield r, answer


def review(root, private, stage, i):
    """Display only deduplicated, parseable whole functions eligible for the grader."""
    import ast
    cases, variants = verified(stage)
    by_name = {c.id:c for c in cases}
    seen = set()
    skipped = Counter()
    for r,text in answers(root,private,i,schedule(cases,variants)):
        c = by_name[r['name']]
        label,src = function(text,c.name,c.args)
        if r['finish']!='stop' or not src:
            skipped[label if r['finish']=='stop' else 'cutoff']+=1
            continue
        clean = ast.unparse(ast.parse(src))
        if clean not in seen:
            seen.add(clean)
            print(clean)
    print('Distinct functions',len(seen),'ineligible responses',dict(skipped))


def grade(root, private, stage):
    cases, variants = verified(stage)
    by_name = {c.id:c for c in cases}
    grades = {}
    for i,model in enumerate(MODELS):
        grades[model] = []
        for r,text in answers(root,private,i,schedule(cases,variants)):
            result = check(by_name[r['name']],dict(answer=text,finish=r['finish']),islower_check=True)
            grades[model].append(dict(name=r['name'],arm=r['arm'],answer_sha256=r['answer_sha256'],**result))
    return grades


def validate(r,g,c):
    require(all(r[k]==g[k] for k in ('arm','name','answer_sha256')), 'Detached grade')
    require((r['finish']=='length')==(g['delivery']=='cutoff'), 'Wrong cutoff accounting')
    if g['delivery'] not in ('plain','fenced'):
        require(g['delivery'] in ('cutoff','format','parse','signature') and g['solved'] is False
                and 'unit' not in g and 'caller' not in g, 'Invalid delivery grade')
        return
    passed = g['example'] is True
    for key,bank in (('unit',c.checks),('caller',c.caller_checks)):
        counts = g[key]
        require(all(type(n) is int and n>0 for n in counts.values())
                and sum(counts.values())==len(bank), 'Incomplete checks')
        passed &= counts.get('pass',0)==len(bank)
    require(g['solved']==passed and 0<=g['grading_seconds']<12,'Invalid solve')


def summarize(rows, grades):
    passed = [g['name'] for g in grades if g['solved']]
    elapsed = round(sum(r['seconds'] for r in rows),5)
    grading = round(sum(g.get('grading_seconds',0) for g in grades),4)
    unsupported = [g['name'] for g in grades if 'unsupported' in g.get('unit',{})]
    delivery = Counter(g['delivery'] for g in grades)
    return dict(passed=passed, solves=len(passed), delivery=dict(delivery),
                delivery_failures=len(rows)-delivery['plain']-delivery['fenced'],
                unsupported=unsupported, example_only=[g['name'] for g in grades
                                                       if g.get('example') and not g['solved']],
                signal_errors=[r['name'] for r in rows if r['thought']!=bool(r['budget'])],
                generated=sum(r['generated'] for r in rows), request_s=elapsed, grading_s=grading,
                verified_per_hour=round(len(passed)*3600/(elapsed+grading),2))


def select(stats):
    eligible = [key for key,v in stats.items() if not v['signal_errors']]
    def rank(key):
        m=stats[key]
        return -m['solves'],m['delivery_failures'],m['request_s']+m['grading_s']
    return min(eligible,key=rank)


def report(root, stage):
    cases, variants = verified(stage)
    jobs = schedule(cases,variants)
    require((root/'exit').read_text().strip()=='0','Incomplete recovery')
    result = dict(stage=stage,verify=guard(root/'verify.csv'))
    grades = json.loads((root/'grades.json').read_text())
    by_name = {c.id:c for c in cases}
    for i,model in enumerate(MODELS):
        rows,info = arm(root,i,jobs)
        inputs = [r['input'] for r in rows]
        if i==0:
            control = inputs
        require(inputs==control,'Unequal rendered input')
        for r,g in zip(rows,grades[model],strict=True):
            validate(r,g,by_name[r['name']])
        def group(items,arm):
            return [item for item in items if item['arm']==arm]
        stats = {a:summarize(group(rows,a),group(grades[model],a)) for a in variants}
        if stage=='dev':
            winner=select(stats)
        elif stage in ('challenge', 'branch', 'evidence'):
            winner='focused256' if stage=='challenge' else 'direct'
            require(not any(s['signal_errors'] for s in stats.values()),'Check challenge signal')
        else:
            from quality.ista110.selection import LOCK
            winner=LOCK[model]
            require(not stats[winner]['signal_errors'],'Recheck locked budget')
        result[model]=dict(info,arms=stats,selected=winner)
    a,b = [result[m]['arms'][result[m]['selected']] for m in MODELS]
    result['comparison']=dict(ista_only=sorted(set(b['passed'])-set(a['passed'])),
                              gaia_only=sorted(set(a['passed'])-set(b['passed'])),
                              ista_wins_both=b['solves']>a['solves'] and b['verified_per_hour']>a['verified_per_hour'])
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('stage',choices=['dev','confirm','challenge','branch','evidence'])
    parser.add_argument('--private',type=Path)
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--inspect',type=int,choices=[0,1])
    modes.add_argument('--reviewed',action='store_true')
    args=parser.parse_args()
    if args.inspect is not None:
        review(args.root,args.private,args.stage,args.inspect)
    else:
        if args.reviewed:
            data=grade(args.root,args.private,args.stage)
            with (args.root/'grades.json').open('x') as f:
                print(json.dumps(data,indent=2),file=f)
        print(json.dumps(report(args.root,args.stage),indent=2))
