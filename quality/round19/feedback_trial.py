"""Replay initial project repairs and prepare one visible-failure correction."""
import argparse
import json
from pathlib import Path

from quality.round19 import evaluate as e, prepare as p, report, layout
from quality.round19.hard import TASKS as HARD


def tasks(label):
    if label == 'feedback':
        from quality.round19.feedback import TASKS
        return TASKS
    return tuple(p.bank('projects')) + tuple(p.bank('projects_check')) + tuple(HARD)


def prompt(name, params, spec, implementation, examples, verdicts):
    lines = [f'Fix this Python function. {spec}', p.FENCE+'python', implementation, p.FENCE]
    for (args, want), verdict in zip(examples, verdicts):
        lines.append(f"{name}({', '.join(map(repr,args))}) expected {want!r} ({verdict})")
    lines += ['The attempted implementation above failed review. Trace the failing inputs and '
              'correct the underlying rule. Prefer a simple different algorithm if needed. '
              'Handle ties, ordering and boundaries. Do not hardcode test cases. '
              'No lambda or raise. Return just the corrected definition.', p.RULES]
    return '\n'.join(lines)


def original_jobs(bank):
    return [p.job(name,'patch',p.joint(name,issue,(a[:4],b[:4]),caller[:2]))
            for name,issue,a,b,caller in bank]


def original(label, root):
    sets = [label] if label == 'feedback' else ['projects','projects_check','projects_hard']
    rows, answers = [], []
    for group in sets:
        path = root/f'lab-19-{group}-first'
        probe, *records = p.read(path/'rows.jsonl')
        if probe['context'] != 32768 or probe['presence_penalty'] != 1.5 or not probe['distinct_controls']:
            raise ValueError('Server controls')
        rows.extend(records)
        answers.extend(p.read(path/'answers.private'))
    bank = tasks(label)
    e.verify(original_jobs(bank),rows)
    if len(rows)!=len(answers) or len(set(t[0] for t in bank)) != len(rows):
        raise ValueError('Mismatch or duplicate')
    for t,r,a in zip(bank,rows,answers):
        if e.digest(a)!=r['answer_sha256']:
            raise ValueError('Changed answer')
        normalized = layout.normalize(a)
        yield t, r, normalized


def prepare_first(label, root, folder):
    grades = []
    for t,r,normalized in original(label,root):
        row, _ = e.assess('projects',t,dict(r,answer_sha256=e.digest(normalized)),normalized)
        row['original_sha256'] = r['answer_sha256']
        grades.append(row)
    folder.mkdir(parents=True,exist_ok=True)
    e.save(folder/'first.jsonl',grades)


def plan(label,root,folder):
    first = p.read(folder/'first.jsonl')
    e.verify(original_jobs(tasks(label)),first)
    jobs, sources = [], {}
    for (t,r,text), graded in zip(original(label,root),first):
        if e.digest(text)!=graded['answer_sha256']:
            raise ValueError('Normalized answer changed')
        if report.accepted(graded):
            continue
        fns = t[2:4]
        src = e.definitions(text,fns) if r['finish']=='stop' else [None,None]
        sources[t[0]] = src
        failed = [i for i in (0,1) if not p.public(graded['results'][i])] or [0,1]
        for part in failed:
            name,params,spec,broken,examples,_ = fns[part]
            # Use the original expression if the answer failed to parse or broke the format.
            implementation = src[part]
            if not implementation:
                implementation = f'def {name}({params}):\n    return {broken}'
                outcomes = ['replacement required']*2
            else:
                outcomes = graded['results'][part]['checks'][:2]
            message = prompt(name,params,spec,implementation,examples,outcomes)
            jobs.append(p.job(t[0],'rewrite',message,part))
    return jobs,sources


def finish(label,root,folder):
    jobs,sources = plan(label,root,folder)
    path = root/f'lab-19-{label}-next'
    probe,*rows = p.read(path/'rows.jsonl')
    if probe['context']!=32768 or probe['presence_penalty']!=1.5 or not probe['distinct_controls']:
        raise ValueError('Unexpected settings')
    e.verify(jobs,rows)
    answers = p.read(path/'answers.private')
    if len(answers)!=len(rows):
        raise ValueError('Missing replies')
    bank = {t[0]:t for t in tasks(label)}
    evaluated = [e.assess('projects',bank[r['name']],r,a) for r,a in zip(rows,answers)]
    combined = []
    for first in p.read(folder/'first.jsonl'):
        name = first['name']
        if name in sources:
            changes = [(r,s) for r,s in evaluated if r['name']==name]
            combined.append(e.combine(bank[name],first,sources[name],changes))
    e.save(folder/'next.jsonl',[r for r,_ in evaluated])
    e.save(folder/'combined.jsonl',combined)


def summary(label):
    folder = p.ROOT/label
    first, retry, merged = [p.read(folder/(k+'.jsonl')) for k in ('first','next','combined')]
    e.verify(original_jobs(tasks(label)), first)
    bank = {t[0]:t for t in tasks(label)}
    for r in first+retry+merged:
        report.validate(bank[r['name']],r,True)
    expected = {}
    for r in first:
        if not report.accepted(r):
            expected[r['name']] = [i for i in (0,1) if not p.public(r['results'][i])] or [0,1]
    if ([(r['name'],r['part']) for r in retry] != [(n,i) for n,v in expected.items() for i in v]
            or list(expected)!=[r['name'] for r in merged]):
        raise ValueError('Selection error')
    before = {r['name']:(r,[r]) for r in first}
    after = before.copy()
    for r in merged:
        n = r['name']
        calls = [x for x in retry if x['name']==n]
        after[n] = (r,[before[n][0]]+calls+[r])
    a,b = report.summarize(before),report.summarize(after)
    gains = [n for n in before if report.solved(after[n][0]) and not report.solved(before[n][0])]
    behavior = [n for n in gains if any('wrong' in s['checks'] and set(s['checks']) <= {'pass','wrong'}
                                       for s in before[n][0]['results'])]
    losses = [n for n in before if report.solved(before[n][0]) and not report.solved(after[n][0])]
    return dict(first=a, correction=b, gains=gains, behavioral_candidates=behavior, losses=losses,
                numeric_gate=len(gains)>=2 and bool(behavior) and not losses and
                b['cutoffs']<=a['cutoffs'] and b['total_s']<=3*a['total_s'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('label', choices=['feedback_dev','feedback'])
    parser.add_argument('stage', choices=['first','next','finish','report'])
    parser.add_argument('--reviewed-root',type=Path)
    parser.add_argument('--output',type=Path)
    args = parser.parse_args()
    label,root,folder = args.label,args.reviewed_root,p.ROOT/args.label
    if args.stage=='first':
        e.save(args.output,original_jobs(tasks(label)))
    elif args.stage=='next':
        if not (folder/'first.jsonl').exists():
            prepare_first(label,root,folder)
        e.save(args.output,plan(label,root,folder)[0])
    else:
        if args.stage=='finish':
            finish(label,root,folder)
        print(json.dumps(summary(label),indent=2))
