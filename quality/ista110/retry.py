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


def review(root,private,first_arms=LOCK,stage='confirm'):
    # Caller checks and grades.json never enter this dispatch decision.
    cases,variants=verified(stage)
    by_name={c.id:c for c in cases}
    result={}
    for i,model in enumerate(MODELS):
        require(first_arms[model]!=RETRY,'No independent follow-up available')
        proposals=answers(root,private,i,schedule(cases,variants))
        result[model]=[visible(by_name[r['name']],r,text) for r,text in proposals
                       if r['arm']==first_arms[model]]
    return result


def choose(first,public):
    require(all(public[k]==first[k] for k in ('arm','name','answer_sha256')),
            'Different proposal')
    require(public['verdict'] in ('delivery','example','pass') and 0<=public['seconds']<=5,
            'Invalid public check')
    return first['arm'] if public['verdict']=='pass' else RETRY


def replay(root,first_arms=LOCK,filename="visible.json",stage='confirm'):
    full=report(root,stage)
    gates=json.loads((root/filename).read_text())
    grades=json.loads((root/'grades.json').read_text())
    result={}
    for i,model in enumerate(MODELS):
        rows=list(map(json.loads,(root/f'{i}.jsonl').read_text().splitlines()))[2:]
        first=[r for r in rows if r['arm']==first_arms[model]]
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
        before=full[model]['arms'][first_arms[model]]['passed']
        result[model]=dict(first=first_arms[model],first_solves=len(before),retried=extra,solves=len(solved),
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
    parser.add_argument('--matched-direct',action='store_true')
    parser.add_argument('--challenge',action='store_true')
    args=parser.parse_args()
    if args.challenge and not args.matched_direct:
        parser.error('Challenge uses matched direct starts')
    stage='challenge' if args.challenge else 'confirm'
    first_arms={m:'direct' for m in MODELS} if args.matched_direct else LOCK
    filename='direct_visible.json' if args.matched_direct else 'visible.json'
    if args.reviewed_private:
        checks=review(args.root,args.reviewed_private,first_arms,stage)
        with (args.root/filename).open('x') as f:
            print(json.dumps(checks,indent=2),file=f)
    print(json.dumps(replay(args.root,first_arms,filename,stage),indent=2))
