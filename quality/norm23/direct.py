"""Complete a matched eight-expert replay, using the three existing control replies."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from quality.norm23.reason import prepare
from quality.budget21.run import payload
from quality.probe22.report import telemetry
from quality.search23 import evaluate as t, wider


def jobs(root):
    schedule=t.p.read(root/'next.jsonl')
    prepare(root/'next.jsonl')
    extra,=t.p.read(root/'wider.jsonl')
    if len(schedule)!=8 or extra['name']!='burst_charge_bills':
        raise ValueError('Wrong comparison')
    return schedule[:5]+[extra]


def prompts(root):
    return [(j['name'],payload(j['text'],512)) for j in jobs(root)]


def collect(root,out):
    folder=root/'direct'
    stats=telemetry(folder,'8')
    controls=t.p.read(out/'search/next.jsonl')
    extra,=t.p.read(out/'search/wider_final.jsonl')
    controls.append(extra['call'])
    first,screen=t.initial_data(out/'search')
    sources={}
    for row,(raw,answer) in zip(first,t.load(root/'first',t.JOBS),strict=True):
        if row['original_sha256']!=raw['answer_sha256']:
            raise ValueError('Wrong initial answer')
        name=row['name']
        sources[name]=t.e.definitions(t.layout.normalize(answer),t.BANK[name][2:4])
    changes=[]
    for base,refs in [(folder,controls[:5]+controls[8:]),(root/'short',controls[5:8])]:
        for r,answer,c in zip(t.p.read(base/'8.jsonl'),t.p.read(base/'8.private'),refs,strict=True):
            if (any(r[k]!=c[k] for k in ('name','prompt_sha256','prompt_tokens')) or r['cached']
                    or not r['observed'] or r['mode']!='8' or r['finish'] not in ('stop','length')
                    or not 0<r['tokens']<=1536):
                raise ValueError('Changed controls')
            r.update(arm='rewrite',part=c['part'])
            changes.append(t.e.assess('projects',t.BANK[r['name']],r,answer))
    finals=[]
    with TemporaryDirectory() as tmp:
        for row in first:
            name=row['name']
            task=t.BANK[name]
            src=sources[name]
            group=[c for c in changes if c[0]['name']==name]
            if not group:
                continue
            merged=t.e.combine(task,row,src,group)
            if name in screen:
                merged['retest']=t.probe(name,src)
            if name==extra['name']:
                merged['wider']=wider.test(name,src[0])
            merged['verified']=t.recheck(task,src,Path(tmp)/name) if t.report.solved(merged) else 0
            finals.append(merged)
    return dict(calls=[c[0] for c in changes],finals=finals,load_s=int((folder/'8.load').read_text()),**stats)


def summary(data,out):
    search=out/'search'
    first,screen=t.initial_data(search)
    initial={r['name']:r for r in first}
    control=t.p.read(search/'next.jsonl')
    wider_call,=t.p.read(search/'wider_final.jsonl')
    calls=data['calls']
    if data['peak_C']>=75 or data['min_MiB']<1200:
        raise ValueError('Unsafe run')
    refs=control[:5]+[wider_call['call']]+control[5:]
    for r,c in zip(calls,refs,strict=True):
        if (any(r[k]!=c[k] for k in ('name','part','prompt_sha256','prompt_tokens')) or
                r['mode']!='8' or r['cached'] or not r['observed'] or not 0<r['tokens']<=1536 or
                r['finish'] not in ('stop','length') or not 0<r['wall_s']<=240):
            raise ValueError('Bad call')
        t.report.validate(t.BANK[r['name']],r,True)
    if [r['name'] for r in data['finals']]!=[n for n in initial if any(c['name']==n for c in calls)]:
        raise ValueError('Missing caller')
    base={r['name'] for r in first if t.report.solved(r)}
    wins=set(base)
    base.update(r['name'] for r in t.p.read(search/'combined.jsonl') if t.report.solved(r))
    wider_result=wider.replay(search)
    base.update(wider_result['gained'])
    base.difference_update(wider_result['lost'])
    if len(base)!=wider_result['solves']:
        raise ValueError('Wrong reference')
    # Share initial requests and both initial screens. Replace only retries and retests.
    elapsed=sum(r['grade_s']+r['wall_s'] for r in first+calls)
    elapsed+=sum(r['grade_s'] for r in list(screen.values())+t.p.read(search/'wider.jsonl'))
    for r in data['finals']:
        n=r['name']
        t.report.validate(t.BANK[n],r,True)
        parts=initial[n]['results'][:2]
        for c in calls:
            if c['name']==n:
                parts[c['part']]=c['results'][0]
        if parts!=r['results'][:2]:
            raise ValueError('Different functions')
        passed=t.report.solved(r) and r['verified']==110
        elapsed+=r['grade_s']
        if n in screen:
            passed=passed and t.report.solved(r['retest'])
            elapsed+=r['retest']['grade_s']
        if n==wider_call['name']:
            passed=passed and r['wider']['status']=='pass'
            elapsed+=r['wider']['grade_s']
        if passed:
            wins.add(n)
        else:
            wins.discard(n)
    return dict(solved=len(wins),gained=sorted(wins-base),lost=sorted(base-wins),
                calls=len(calls),cutoffs=sum(c['finish']=='length' for c in calls),
                modules_passed=sum(t.report.solved(c) for c in calls),
                request_grade_s=round(elapsed,3),fixes_hour=round(3600*len(wins)/elapsed,2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['prompts','grade','report'])
    parser.add_argument('--out',type=Path,default=Path('results/2026-12-13/lab-23'))
    parser.add_argument('--reviewed',type=Path)
    args=parser.parse_args()
    path=args.out/'direct.json'
    if args.stage!='report' and not args.reviewed:
        parser.error('Specify the reviewed private root')
    if args.stage=='prompts':
        print(json.dumps(prompts(args.reviewed)))
    else:
        if args.stage=='grade':
            data=collect(args.reviewed,args.out)
            summary(data,args.out)
            with path.open('x') as stream:
                print(json.dumps(data,indent=2),file=stream)
        print(json.dumps(summary(json.loads(path.read_text()),args.out),indent=2))
