"""Isolated first-pass extension, using the same choices and solvers as the main comparison."""
import argparse
import json
from pathlib import Path

from quality.decomp45.prepare import digest, inputs
from quality.plan46.collect import checked
from .challenge import TASKS
from .challenge_cases import cases
from .collect import permitted, safe_assess
from .prepare import OUT, manifest, policy, problems, solvers, stage
from .report import table, unique
from .route import choice, prompt
from .strategies import generate, ARMS
from .tasks import TASKS as CODE
from .general import GENERAL


def tasks():
    return [dict(id=k,problem=v,external='') for k,v in inputs(TASKS).items()]


def menus():
    selected = policy()
    return [dict(id=job['id'],requests=[
        [label,prompt(job['problem'],selected,flip),256] for label,flip in (
            [('pick',False),('reverse',True)] if i%2==0 else [('reverse',True),('pick',False)])])
            for i,job in enumerate(tasks())]


def prepare(root):
    stage(root/'hardpick',menus())
    work = root/'hard'
    solvers(work)
    (work/'jobs.json').write_text(json.dumps(tasks(),indent=2))
    manifest(work)


def decisions(root):
    health, items = checked(root/'hardpick',menus())
    rows = {}
    for (key, label), item in items.items():
        pick, valid = choice(item['answer'],item['finish'])
        rows.setdefault(key,{})[label] = dict(pick=pick,valid=valid,call=item['calls'][0])
    return dict(policy=policy(),guard=health,rows=rows)


def score(root):
    health, items = checked(root/'hard',tasks(),generate)
    rows, web = [], []
    for t, job in zip(TASKS,tasks(),strict=True):
        key = t['id']
        tests = cases(key)
        def assess(text,finish):
            if not permitted(text):
                return dict(status='restricted',checks={'withheld':len(tests)},grade_s=0)
            return safe_assess(t,text,finish,tests)
        for arm in ARMS:
            item = items[key,arm]
            rows.append(dict(id=key,arm=arm,group=t['group'],calls=item['calls'],
                             **assess(item['answer'],item['finish'])))
        path = root/'hardopus'/(key+'.private')
        if path.exists():
            text = path.read_text()
            web.append(dict(id=key,answer_sha256=digest(text),task_sha256=digest(job['problem']),
                            **assess(text,'stop')))
    return dict(guard=health,rows=rows,opus=web)


def read(name):
    return json.loads((OUT/(name+'.json')).read_text())


def combined():
    hard = read('hard')
    records = unique(read('run')['rows']+hard['rows'],lambda r:(r['id'],r['arm']))
    web = unique(read('opus')['rows']+hard['opus'],lambda r:r['id'])
    choices = read('choices')['rows'] | read('hardchoices')['rows']
    all_tasks = CODE+GENERAL+TASKS
    if len(choices)!=30 or len(records)!=120 or len(all_tasks)!=30:
        raise ValueError('Incomplete bank')
    for job in problems()+tasks():
        if job['id'] in web and web[job['id']]['task_sha256']!=digest(job['problem']):
            raise ValueError('Unexpected task')
    return {key:table([t for t in group if t['id'] in web],records,choices,web)
            for key,group in [('extension',TASKS),('all_code',CODE+TASKS),('all',all_tasks)]
            if any(t['id'] in web for t in group)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('prepare','choose','reviewed','report'))
    parser.add_argument('root',type=Path,nargs='?')
    args = parser.parse_args()
    if args.phase=='prepare':
        prepare(args.root)
    else:
        output = combined() if args.phase=='report' else (
            decisions(args.root) if args.phase=='choose' else score(args.root))
        print(json.dumps(output,indent=2))
