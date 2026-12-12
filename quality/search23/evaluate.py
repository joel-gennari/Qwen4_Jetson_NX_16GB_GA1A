"""Two shared stages. Only the restricted worker sees manually reviewed synthetic source."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, time

from quality.budget21.workflow import load, recheck
from quality.round19 import evaluate as e, feedback_trial as f, layout, prepare as p, report
from quality.search23.cases import TASKS, SEARCH

BANK = {t[0]:t for t in TASKS}
JOBS = f.original_jobs(TASKS)


def visible(row):
    """The first two caller inputs match module A's first two inputs exactly."""
    a, b, caller = row['results']
    bad = [i for i,r in enumerate((a,b)) if r['checks'][:4] != ['pass']*4]
    if not bad and not p.public(caller):
        # A has already returned both required values. The composed failure is downstream.
        return [1]
    return bad


def probe(name, sources):
    start = monotonic()
    results = [e.test(fn[0],src,tests) for fn,src,tests in
               zip(BANK[name][2:4],sources,SEARCH[name])]
    return dict(name=name,results=results,grade_s=round(monotonic()-start,5))


def targets(initial, screen):
    if visible(initial):
        return visible(initial)
    return [i for i,part in enumerate(screen[initial['name']]['results']) if part['status']!='pass']


def evidence(row, screen, i):
    name = row['name']
    task = BANK[name]
    if not visible(row):
        return SEARCH[name][i],screen[name]['results'][i]['checks']
    cases = task[2+i][4]
    checks = row['results'][i]['checks'][:4]
    if checks==['pass']*4:
        # The input to B and the expected output are both visible to the caller.
        cases = [([value],want) for (_,value),(_,want) in zip(task[2][4],task[4][2])] + cases
        checks = row['results'][2]['checks'][:2] + checks
    return cases, checks or ['replacement required']*4


def plan(first, screen, sources):
    for row in first:
        name = row['name']
        for i in targets(row,screen):
            fn, params, spec, broken = BANK[name][2+i][:4]
            cases, checks = evidence(row,screen,i)
            failure = next(j for j,x in enumerate(checks) if x!='pass')
            other = next((j for j,x in enumerate(checks) if x=='pass'),int(failure==0))
            ids = [failure,other]
            code = sources[name][i] or f'def {fn}({params}):\n    return {broken}'
            text = f.prompt(fn,params,spec,code,[cases[j] for j in ids],[checks[j] for j in ids])
            yield dict(p.job(name,'rewrite',text,i),budget=512)


def review_gap(folder):
    # Time since local retrieval. This includes scheduling delays and is not human effort.
    return round(max(0,time()-(folder/'answers.private').stat().st_mtime),3)


def prepare(root,out):
    delay = review_gap(root/'first')
    data = load(root/'first',JOBS)
    e.verify(JOBS,[r for r,_ in data])
    first, screen, sources = [], {}, {}
    for raw,answer in data:
        name = raw['name']
        text = layout.normalize(answer)
        row,src = e.assess('projects',BANK[name],dict(raw,answer_sha256=e.digest(text)),text)
        first.append(dict(row,original_sha256=raw['answer_sha256']))
        sources[name] = src
        if not visible(row):
            screen[name] = probe(name,src)
    jobs = list(plan(first,screen,sources))
    e.save(out/'first.jsonl',first)
    e.save(out/'probes.jsonl',screen.values())
    e.save(out/'first_gap.jsonl',[dict(retrieval_to_grading_s=delay)])
    return jobs


def verify_retries(rows, first, screen):
    expected = [(r['name'],i) for r in first for i in targets(r,screen)]
    if [(r['name'],r['part']) for r in rows]!=expected:
        raise ValueError('Incomplete or unmatched correction')
    for r in rows:
        if (r['arm']!='rewrite' or r['budget']!=512 or r['limit']!=1536 or not r['observed']
                or r['route']!='edits' or r['cached'] or r['finish'] not in ('length','stop')
                or not 0<r['wall_s']<=90 or not 0<r['tokens']<=1536 or r['generation_ms']<=0):
            raise ValueError('Unexpected correction controls')


def initial_data(out):
    first = p.read(out/'first.jsonl')
    e.verify(JOBS,first)
    probes = p.read(out/'probes.jsonl')
    if [r['name'] for r in probes] != [r['name'] for r in first if not visible(r)]:
        raise ValueError('Wrong screened projects')
    return first,{r['name']:r for r in probes}


def finish(root,out):
    first,screen = initial_data(out)
    sources = {}
    for row,(raw,answer) in zip(first,load(root/'first',JOBS)):
        text = layout.normalize(answer)
        if row['original_sha256']!=raw['answer_sha256'] or row['answer_sha256']!=e.digest(text):
            raise ValueError('Changed first response')
        name = row['name']
        sources[name] = e.definitions(text,BANK[name][2:4]) if raw['finish']=='stop' else [None,None]
    jobs = list(plan(first,screen,sources))
    delay = review_gap(root/'next') if jobs else 0
    data = load(root/'next',jobs) if jobs else []
    verify_retries([r for r,_ in data],first,screen)
    pairs = [e.assess('projects',BANK[r['name']],r,answer) for r,answer in data]
    merged,retained,receipts = [],[],[]
    with TemporaryDirectory() as temp:
        for row in first:
            n = row['name']
            task = BANK[n]
            src = sources[n]
            changes = [(r,s) for r,s in pairs if r['name']==n]
            if report.solved(row):
                receipts.append(dict(name=n,stage='first',checks=recheck(task,src,Path(temp)/('initial-'+n))))
            if changes:
                final = e.combine(task,row,src,changes)
                merged.append(final)
                if n in screen:
                    retained.append(probe(n,src))
                if report.solved(final):
                    receipts.append(dict(name=n,stage='merged',checks=recheck(task,src,Path(temp)/n)))
    e.save(out/'next.jsonl',[r for r,_ in pairs])
    e.save(out/'combined.jsonl',merged)
    e.save(out/'retest.jsonl',retained)
    e.save(out/'verified.jsonl',receipts)
    e.save(out/'next_gap.jsonl',[dict(retrieval_to_grading_s=delay)])


def summary(out):
    first,screen = initial_data(out)
    calls,merged,retest,verified = [p.read(out/(k+'.jsonl')) for k in ('next','combined','retest','verified')]
    verify_retries(calls,first,screen)
    for r in first+calls+merged:
        report.validate(BANK[r['name']],r,True)
    if [r['name'] for r in merged]!=[r['name'] for r in first if targets(r,screen)]:
        raise ValueError('Wrong reassembly')
    if [r['name'] for r in retest]!=[r['name'] for r in merged if r['name'] in screen]:
        raise ValueError('Missing follow-up probes')
    for r in list(screen.values())+retest:
        if len(r['results'])!=2:
            raise ValueError('Incomplete screen')
        for part,cases in zip(r['results'],SEARCH[r['name']]):
            size = 0 if part['status']=='format' else len(cases)
            if len(part['checks'])!=size or (part['status']=='pass')!=(set(part['checks'])=={'pass'}):
                raise ValueError('Invalid probe grades')
    receipts = []
    for r in first:
        name = r['name']
        count = sum(len(fn[-2])+len(fn[-1]) for fn in BANK[name][2:])
        if report.solved(r):
            receipts.append(dict(name=name,stage='first',checks=count))
        if targets(r,screen):
            final, = [x for x in merged if x['name']==name]
            parts = r['results'][:2]
            for c in calls:
                if c['name']==name:
                    parts[c['part']] = c['results'][0]
            if final['results'][:2]!=parts:
                raise ValueError('Wrong reassembled module')
            if report.solved(final):
                receipts.append(dict(name=name,stage='merged',checks=count))
    if receipts!=verified:
        raise ValueError('Missing file verification')
    result = {}
    wins = {}
    for stage in ('first','four','search'):
        policy = {}
        redundant = 0
        for r in first:
            n = r['name']
            attempts = [r]
            final = r
            if stage=='search' and n in screen:
                attempts.append(screen[n])
            if stage!='first' and (visible(r) or (stage=='search' and targets(r,screen))):
                changes = [c for c in calls if c['name']==n]
                redundant += sum(r['results'][c['part']]['status']=='pass' for c in changes)
                final, = [x for x in merged if x['name']==n]
                attempts.extend(changes+[final])
                attempts.extend(x for x in retest if x['name']==n)
            policy[n] = final,attempts
        item = report.summarize(policy)
        wins[stage] = {n for n,(r,_) in policy.items() if report.solved(r)}
        flagged = {n for n,(r,_) in policy.items() if visible(r)}
        if stage=='search':
            flagged.update(r['name'] for r in retest if not report.solved(r))
        item.update(flagged=sorted(flagged),false_passes=sorted(set(BANK)-flagged-wins[stage]),
                    unnecessary_retries=redundant)
        result[stage] = item
    result.update(screened=len(screen),checks=sum(len(v['checks']) for r in screen.values() for v in r['results']),
                  missed_by_four=sorted(set(screen)-wins['first']),
                  caught_by_search=[r['name'] for r in first if r['name'] in screen and targets(r,screen)],
                  failed_retests=[r['name'] for r in retest if not report.solved(r)],
                  gained=sorted(wins['search']-wins['four']),lost=sorted(wins['four']-wins['search']),
                  review_gaps_s=[p.read(out/(k+'_gap.jsonl'))[0]['retrieval_to_grading_s'] for k in ('first','next')])
    return result
