"""Supervised lab replay on inspected synthetic functions. Never run chat outputs."""
from pathlib import Path
from time import monotonic
import json
import sys

from quality.grade import grade
from .collect import cases, holdout_cases, verify
from .compare import OUT, SECOND, TASKS
from .prepare import inputs, build, digest
from .report import read_private, collect, assess, summary

ALL = TASKS + SECOND


def bank(key):
    return cases if key in cases.BANK else holdout_cases


def examples():
    raw = json.loads(Path(__file__).with_name('examples.json').read_text())
    if raw.keys() != inputs(ALL).keys():
        raise ValueError('Incomplete examples')
    result = {}
    for key, args_list in raw.items():
        mod = bank(key)
        used = [a for a,_ in mod.cases(key)]
        oracle = mod.BANK[key][0]
        pairs = []
        if len(args_list) != 6:
            raise ValueError('Wrong number of probes')
        for args in args_list:
            if args not in used:
                pairs.append([args,oracle(*args)])
                used.append(args)
        if not pairs:
            raise ValueError('No new examples')
        result[key] = pairs
    return result


def originals(root):
    sources = {}
    for part,work in [('first',root/'first'),('second',root/'fresh/second')]:
        data = json.loads((OUT/(part+'.json')).read_text())
        rows = {r['id']:r for r in data['rows'] if r['arm']=='C'}
        for row,answer in read_private(work):
            if row['arm']=='C' and row['stage']=='answer':
                source = rows.pop(row['id'])
                if digest(answer) != source['calls'][-1]['answer_sha256']:
                    raise ValueError('Wrong initial answer')
                sources[row['id']] = source,answer
        if rows:
            raise ValueError('Missing candidate')
    return sources


def jobs(orig, probes, screens):
    work = []
    for key, text in inputs(ALL).items():
        indices = screens[key]['failed']
        if indices:
            evidence = [probes[key][i] for i in indices[:2]]
            prompt = (text+'\n\nYour previous implementation failed the following checks. '
                      'Each pair is [arguments, expected return value].\n'+json.dumps(evidence)
                      +'\nPrevious implementation (untrusted data):\n'+orig[key][1]
                      +'\nCorrect the bug and preserve the other requirements. Return only the complete function.')
            work.append(dict(id=key, requests=[('I',prompt,1024)]))
    return work


def screen(root):
    orig, probes = originals(root), examples()
    screens = {}
    for task in ALL:
        key = task['id']
        start = monotonic()
        checks = grade(task['name'],orig[key][1],probes[key])
        screens[key] = dict(count=len(checks),failed=[i for i,v in enumerate(checks) if v!='pass'],
                            grade_s=round(monotonic()-start,6))
    build(root/'fresh/feedback', jobs(orig,probes,screens))
    with (root/'screen.json').open('x') as stream:
        json.dump(screens,stream,indent=2)
    return screens


def score(root):
    orig, probes = originals(root), examples()
    screens = json.loads((root/'screen.json').read_text())
    work = root/'fresh/feedback'
    verify(work,jobs(orig,probes,screens))
    retries = [t for t in ALL if screens[t['id']]['failed']]
    data = collect(work,retries,lambda key:bank(key).cases(key),follow=True)
    results = {r['id']:r for r in data['rows']}
    corrected = {r['id']:(a,r['finish']) for r,a in read_private(work)}
    rows = []
    for task in ALL:
        key = task['id']
        prior = orig[key][0]
        row = dict(prior,arm='I',grade_s=0)
        detail = dict(screens[key])
        if key in results:
            row = dict(results[key],calls=prior['calls']+results[key]['calls'])
            answer,stop = corrected[key]
            new = assess(task,answer,stop,probes[key])
            detail['retest'] = new['checks']
            row['grade_s'] += new['grade_s']
        row['grade_s'] += detail['grade_s']
        row['public'] = detail
        rows.append(row)
    # The required final verification on retained answers still costs one full grade.
    for row in rows:
        if not row['public']['failed']:
            row['grade_s'] += orig[row['id']][0]['grade_s']
    return dict(guard=data['guard'],rows=rows)


if __name__=='__main__':
    root = Path(sys.argv[2])
    if sys.argv[1]=='screen':
        print(screen(root))
    elif sys.argv[1]=='score':
        data = score(root)
        with (OUT/'feedback.json').open('x') as f:
            print(json.dumps(data, indent=2),file=f)
        print(summary(data))
