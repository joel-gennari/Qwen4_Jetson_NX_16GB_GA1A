"""Post-hoc integer magnitudes. One more screen on untouched, accepted functions."""
import argparse
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from quality.search23.cases import RULES, SEARCH_LISTS
from quality.search23.evaluate import (BANK, JOBS, SEARCH, initial_data, summary, targets, probe,
                                       e, p, f, layout, load, report, recheck)


def inputs(name):
    fn = BANK[name][2]
    prior = SEARCH_LISTS+[args[0] for args,_ in fn[4]+fn[5]]
    reference = RULES[list(BANK).index(name)][0]
    return [([list(x)],reference(list(x))) for n in range(1,4)
            for x in product(range(-2,3),repeat=n) if list(x) not in prior]


def test(name,source):
    start = monotonic()
    result = e.test(BANK[name][2][0],source,inputs(name))
    return dict(name=name,**result,grade_s=round(monotonic()-start,5))


def accepted(out):
    first,screen = initial_data(out)
    return {r['name']:r for r in first if r['name'] in screen and not targets(r,screen)}


def jobs(rows,sources):
    for r in rows:
        name = r['name']
        if r['status']=='pass':
            continue
        cases = inputs(name)
        checks = r['checks']
        k = next(i for i,x in enumerate(checks) if x!='pass')
        pair = [k,next((i for i,x in enumerate(checks) if x=='pass'),int(k==0))]
        fn,params,spec = BANK[name][2][:3]
        text = f.prompt(fn,params,spec,sources[name][0],[cases[i] for i in pair],[checks[i] for i in pair])
        yield dict(p.job(name,'rewrite',text,0),budget=512)


def run(root,out,stage):
    first = accepted(out)
    sources = {}
    for raw,answer in load(root/'first',JOBS):
        name = raw['name']
        if name in first:
            if first[name]['original_sha256']!=raw['answer_sha256']:
                raise ValueError('Changed first response')
            sources[name] = e.definitions(layout.normalize(answer),BANK[name][2:4])
    path = out/'wider.jsonl'
    if stage=='next':
        rows = [test(n,src[0]) for n,src in sources.items()]
        e.save(path,rows)
        for job in jobs(rows,sources):
            print(json.dumps(job))
        return
    requests = list(jobs(p.read(path),sources))
    results = []
    for r,answer in load(root/'wider',requests):
        n = r['name']
        task,src = BANK[n],sources[n]
        change = e.assess('projects',task,r,answer)
        final = e.combine(task,first[n],src,[change])
        with TemporaryDirectory() as tmp:
            verified = recheck(task,src,Path(tmp)/n) if report.solved(final) else 0
        results.append(dict(name=n,call=change[0],final=final,verified=verified,
                            original=probe(n,src),wider=test(n,src[0])))
    e.save(out/'wider_final.jsonl',results)


def replay(out):
    first = accepted(out)
    rows = p.read(out/'wider.jsonl')
    results = p.read(out/'wider_final.jsonl')
    if ([r['name'] for r in rows]!=list(first) or
            [r['name'] for r in results]!=[r['name'] for r in rows if r['status']!='pass']):
        raise ValueError('Unexpected retry')
    for r in rows+[x['wider'] for x in results]:
        if len(r['checks'])!=len(inputs(r['name'])) or (r['status']=='pass')!=(set(r['checks'])=={'pass'}):
            raise ValueError('Unexpected wider grades')
    gained,lost = [],[]
    elapsed = sum(r['grade_s'] for r in rows)
    for r in results:
        n = r['name']
        c,final = r['call'],r['final']
        report.validate(BANK[n],c,True)
        report.validate(BANK[n],final,True)
        if (any(r[key]['name']!=n for key in ('call','final','original','wider')) or
                c['part']!=0 or c['budget']!=512 or c['route']!='edits' or c['cached'] or not c['observed']
                or c['limit']!=1536 or c['finish'] not in ('length','stop') or
                final['results'][:2]!=[c['results'][0],first[n]['results'][1]] or
                [len(x['checks']) for x in r['original']['results']]!=[len(x) for x in SEARCH[n]]):
            raise ValueError('Unexpected correction')
        elapsed += c['wall_s']+sum(r[key]['grade_s'] for key in ('call','final','original','wider'))
        solved = (report.solved(final) and r['verified']==110 and report.solved(r['original'])
                  and r['wider']['status']=='pass')
        if solved!=report.solved(first[n]):
            (gained if solved else lost).append(n)
    previous = summary(out)['search']
    total = elapsed+previous['total_s']
    solves = previous['solves']+len(gained)-len(lost)
    return dict(projects=len(rows),checks=sum(len(r['checks']) for r in rows),calls=len(results),
                gained=gained,lost=lost,solves=solves,extra_s=round(elapsed,3),total_s=round(total,3),
                fixes_hour=round(3600*solves/total,2))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['next','finish','report'])
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--reviewed',type=Path)
    args = parser.parse_args()
    if args.stage!='report':
        if not args.reviewed:
            parser.error('Review the private answers first')
        run(args.reviewed,args.out,args.stage)
    if args.stage!='next':
        print(json.dumps(replay(args.out),indent=2))
