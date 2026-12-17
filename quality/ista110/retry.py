"""Secondary replay. Decide on retries using only a separate public example run."""
from pathlib import Path
import argparse
import json
from time import monotonic

from quality.grade import grade
from quality.response_format import function
from quality.ista110.plan import schedule
from quality.ista110.bundle import verified
from quality.ista110.report import MODELS, answers, report, require
from quality.ista110.selection import LOCK

RETRY = 'guided512'


def visible(case, row, answer):
    start = monotonic()
    _,src = function(answer,case.name,case.args)
    if row['finish']!='stop' or not src:
        status='delivery'
    else:
        verdict, = grade('run',case.wrap(src),[case.example],islower_check=True)
        status = 'pass' if verdict=='pass' else 'example'
    return dict(name=case.id, arm=row['arm'], answer_sha256=row['answer_sha256'],
                verdict=status, seconds=round(monotonic()-start,5))


def review(root,private):
    # Caller checks and grades.json never enter this dispatch decision.
    cases,variants=verified('confirm')
    by_name={c.id:c for c in cases}
    result={}
    for i,model in enumerate(MODELS):
        require(LOCK[model]!=RETRY,'No independent follow-up available')
        proposals=answers(root,private,i,schedule(cases,variants))
        result[model]=[visible(by_name[r['name']],r,text) for r,text in proposals
                       if r['arm']==LOCK[model]]
    return result


def choose(first,public):
    require(all(public[k]==first[k] for k in ('arm','name','answer_sha256')),
            'Different proposal')
    require(public['verdict'] in ('delivery','example','pass') and 0<=public['seconds']<=5,
            'Invalid public check')
    return first['arm'] if public['verdict']=='pass' else RETRY


def replay(root):
    full=report(root,'confirm')
    gates=json.loads((root/'visible.json').read_text())
    grades=json.loads((root/'grades.json').read_text())
    result={}
    for i,model in enumerate(MODELS):
        rows=list(map(json.loads,(root/f'{i}.jsonl').read_text().splitlines()))[2:]
        first=[r for r in rows if r['arm']==LOCK[model]]
        require(not full[model]['arms'][RETRY]['signal_errors'],'Unconfirmed Short')
        extra=[]
        final=[]
        visible_s=0
        for r,public in zip(first,gates[model],strict=True):
            arm=choose(r,public)
            visible_s+=public['seconds']
            if arm==RETRY:
                extra.append(r['name'])
            final.append((r['name'],arm))
        charged={(r['name'],r['arm']) for r in first} | set(final)
        request_s=sum(r['seconds'] for r in rows if (r['name'],r['arm']) in charged)
        grading_s=sum(g.get('grading_seconds',0) for g in grades[model] if (g['name'],g['arm']) in charged)
        solved=[g['name'] for g in grades[model] if (g['name'],g['arm']) in final and g['solved']]
        before=full[model]['arms'][LOCK[model]]['passed']
        result[model]=dict(first=LOCK[model],first_solves=len(before),retried=extra,solves=len(solved),
                           gained=sorted(set(solved)-set(before)),lost=sorted(set(before)-set(solved)),
                           example_missed=sorted(set(r['name'] for r in first)-set(extra)-set(before)),
                           request_s=round(request_s,4),grading_s=round(grading_s,4),
                           public_s=round(visible_s,5),
                           verified_per_hour=round(3600*len(solved)/(request_s+grading_s+visible_s),2))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--reviewed-private',type=Path)
    args=parser.parse_args()
    if args.reviewed_private:
        checks=review(args.root,args.reviewed_private)
        with (args.root/'visible.json').open('x') as f:
            print(json.dumps(checks,indent=2),file=f)
    print(json.dumps(replay(args.root),indent=2))
