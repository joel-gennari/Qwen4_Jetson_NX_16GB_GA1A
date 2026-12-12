"""Two explicit review checkpoints. Only run on the frozen synthetic cases."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from quality.budget21.cases import TASKS
from quality.budget21.run import BUDGETS, LIMIT
from quality.round19 import evaluate as e, feedback_trial as f, files, layout, prepare as p, report

BANK = {t[0]: t for t in TASKS}


def schedule(prompts):
    for i, prompt in enumerate(prompts):
        shift = i % len(BUDGETS)
        for budget in BUDGETS[shift:]+BUDGETS[:shift]:
            yield dict(prompt, budget=budget)


def targets(row):
    if report.accepted(row):
        return []
    return [i for i in (0, 1) if not p.public(row['results'][i])] or [0, 1]


def corrections(first, sources):
    for row in first:
        name = row['name']
        for i in targets(row):
            fn, params, spec, broken, examples, _ = BANK[name][2+i]
            src = sources[name][i]
            outcomes = row['results'][i]['checks'][:2] if src else ['replacement required']*2
            code = src or f'def {fn}({params}):\n    return {broken}'
            yield p.job(name, 'rewrite', f.prompt(fn,params,spec,code,examples,outcomes), i)


def load(folder, jobs):
    if (folder/'exit').read_text().strip() != '0':
        raise ValueError('Failed dispatch')
    probe, *rows = p.read(folder/'rows.jsonl')
    answers = p.read(folder/'answers.private')
    if (probe['context'] != 32768 or not probe['distinct_controls'] or probe['presence_penalty'] != 1.5
            or len(answers) != len(jobs) or len(rows) != len(jobs)):
        raise ValueError('Controls or count')
    for j, r, a in zip(jobs, rows, answers):
        if (e.digest(a) != r['answer_sha256'] or e.digest(j['text']) != r['prompt_sha256']
                or any(j[k] != r[k] for k in j if k != 'text')):
            raise ValueError('Changed response or request')
    return list(zip(rows, answers))


def first_stage(folder, out):
    jobs = f.original_jobs(TASKS)
    data = load(folder, jobs)
    e.verify(jobs, [r for r, _ in data])
    first, sources = [], {}
    for r, answer in data:
        text = layout.normalize(answer)
        row, src = e.assess('projects', BANK[r['name']], dict(r, answer_sha256=e.digest(text)), text)
        first.append(dict(row, original_sha256=r['answer_sha256']))
        sources[r['name']] = src
    e.save(out/'first.jsonl', first)
    return list(schedule(corrections(first, sources)))


def recheck(task, src, path):
    a, b = task[2:4]
    copied = files.materialize(task, src, path)
    results = [e.test(fn[0], code, fn[4]+fn[5]) for fn, code in zip((a,b),copied)]
    results.append(e.pipeline(task,copied))
    if not all(part['status']=='pass' for part in results):
        raise ValueError('File round trip failed')
    return sum(len(part['checks']) for part in results)


def second_stage(root, out):
    first = p.read(out/'first.jsonl')
    jobs = f.original_jobs(TASKS)
    e.verify(jobs,first)
    sources = {}
    for row, (raw, answer) in zip(first, load(root/'first',jobs)):
        text = layout.normalize(answer)
        if row['original_sha256'] != raw['answer_sha256'] or e.digest(text) != row['answer_sha256']:
            raise ValueError('Changed first answer')
        name = row['name']
        sources[name] = e.definitions(text,BANK[name][2:4]) if raw['finish']=='stop' else [None,None]
    retry_jobs = list(schedule(corrections(first,sources)))
    data = load(root/'next',retry_jobs)
    verify_retries(first, [r for r, _ in data])
    pairs = [e.assess('projects', BANK[r['name']], r, answer) for r, answer in data]
    merged, verified = [], []
    with TemporaryDirectory() as temp:
        for b in (None, *BUDGETS):
            for initial in first:
                name = initial['name']
                src = sources[name].copy()
                row = initial
                if b is not None and targets(initial):
                    changes = [(r, code) for r,code in pairs if r['name']==name and r['budget']==b]
                    row = e.combine(BANK[name], initial, src, changes)
                    merged.append(dict(row,budget=b))
                if report.solved(row):
                    count = recheck(BANK[name],src,Path(temp)/f'{b}-{name}')
                    verified.append(dict(name=name,budget=b,checks=count))
    e.save(out/'next.jsonl',[r for r,_ in pairs])
    e.save(out/'combined.jsonl',merged)
    e.save(out/'verified.jsonl',verified)


def verify_retries(first, rows):
    expected = list(schedule(dict(name=r['name'],part=i) for r in first for i in targets(r)))
    if len(rows)!=len(expected):
        raise ValueError('Incomplete correction bank')
    hashes = {}
    for job,r in zip(expected,rows):
        key = r['name'],r['part']
        if (any(r[k]!=v for k,v in job.items()) or r['arm']!='rewrite' or r['limit']!=LIMIT
                or r['route']!='edits' or r['cached']!=0 or r['observed']!=bool(r['budget'])
                or not 0<r['wall_s']<=90 or not 0<r['tokens']<=LIMIT or r['finish'] not in ('length','stop')
                or r['generation_ms']<=0):
            raise ValueError('Retry control mismatch')
        fingerprint = r['prompt_sha256']
        if hashes.setdefault(key,fingerprint)!=fingerprint:
            raise ValueError('Unmatched feedback')


def summary(out):
    first, retry, merged, verified = [p.read(out/(key+'.jsonl'))
                                      for key in ('first','next','combined','verified')]
    e.verify(f.original_jobs(TASKS),first)
    verify_retries(first,retry)
    for r in first+retry+merged:
        report.validate(BANK[r['name']],r,True)
    if [(r['name'],r['budget']) for r in merged] != [
            (row['name'],b) for b in BUDGETS for row in first if targets(row)]:
        raise ValueError('Unmatched project')
    result = {}
    winning = {}
    checks = []
    for b in (None,*BUDGETS):
        key = 'first' if b is None else str(b)
        policy = {r['name']:(r,[r]) for r in first}
        calls = [r for r in retry if r['budget']==b]
        for final in merged:
            if final['budget']!=b:
                continue
            n = final['name']
            initial = policy[n][0]
            changes = [r for r in calls if r['name']==n]
            parts = initial['results'][:2]
            for r in changes:
                parts[r['part']] = r['results'][0]
            if final['results'][:2]!=parts:
                raise ValueError('Wrong replacement')
            policy[n] = final,[initial]+changes+[final]
        winners = {n for n,(r,_) in policy.items() if report.solved(r)}
        winning[key] = winners
        for n in policy:
            if n in winners:
                count = sum(len(fn[-1])+len(fn[-2]) for fn in BANK[n][2:])
                checks.append(dict(name=n,budget=b,checks=count))
        result[key] = item = report.summarize(policy)
        item['gained'] = sorted(winners-winning['first'])
        item['lost'] = sorted(winning['first']-winners)
        item['visible_failures'] = len(item.pop('flagged'))
        measured = calls if b is not None else first
        if measured:
            item['stage_tokens_s'] = round(1000*sum(r['tokens'] for r in measured) /
                                          sum(r['generation_ms'] for r in measured),2)
        delta = len(winners)-len(winning['first'])
        item['seconds_per_extra'] = round((item['total_s']-result['first']['total_s'])/delta,2) if delta>0 else None
    if verified != checks:
        raise ValueError('Missing file verification')
    a,b = result['256'],result['512']
    result['lost_vs_512'] = sorted(winning['512']-winning['256'])
    result['gained_vs_512'] = sorted(winning['256']-winning['512'])
    result['qualifies'] = bool(len(retry)>=9 and not result['lost_vs_512'] and a['cutoffs']<=b['cutoffs']
                               and a['seconds_per_extra'] and b['seconds_per_extra']
                               and a['seconds_per_extra']<b['seconds_per_extra'])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['first','next','finish','report'])
    parser.add_argument('--reviewed',type=Path,help='Private root containing reviewed synthetic replies')
    parser.add_argument('--out',type=Path,default=Path('results/2026-12-13/lab-21'))
    args = parser.parse_args()
    if args.stage in ('next','finish') and not args.reviewed:
        parser.error('Review the private synthetic answers first, then supply --reviewed')
    if args.stage == 'first':
        for job in f.original_jobs(TASKS):
            print(json.dumps(job))
    elif args.stage == 'next':
        args.out.mkdir(parents=True,exist_ok=True)
        for job in first_stage(args.reviewed/'first',args.out):
            print(json.dumps(job))
    else:
        if args.stage=='finish':
            second_stage(args.reviewed,args.out)
        print(json.dumps(summary(args.out),indent=2))
