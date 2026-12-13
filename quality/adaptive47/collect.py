"""Private Mac collector. Review every synthetic reply as text before screening or scoring."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from time import monotonic

from quality.decomp45.prepare import digest
from quality.grade import grade
from quality.decomp45.solve import correction
from quality.plan46.collect import checked, safe_assess, UNSAFE_ROTOR
from quality.public32.prepare import RULES
from .cases import cases, examples
from .general import GENERAL, expected
from .prepare import decisions, policy, problems, stage
from .route import choice
from .strategies import ARMS, generate
from .tasks import TASKS


# Add hashes here only after manual text review. Keep rejected candidates in
# the denominator, and never send them to the sandbox or correction prompt.
WITHHELD = {UNSAFE_ROTOR}


def permitted(text):
    return digest(text) not in WITHHELD


def choose(work):
    selected = policy()
    health, items = checked(work, decisions(selected))
    rows = {}
    for (key, label), item in items.items():
        pick, valid = choice(item['answer'], item['finish'])
        rows.setdefault(key, {})[label] = dict(pick=pick, valid=valid, call=item['calls'][0])
    return dict(policy=selected, guard=health, rows=rows)


def screen(items):
    result = {}
    for task in TASKS:
        key = task['id']
        probes = examples(key)
        result[key] = {}
        for arm in ARMS:
            item = items[key,arm]
            start = monotonic()
            statuses = ['blocked']*len(probes)
            if item['finish']=='stop' and item['answer'].strip() and permitted(item['answer']):
                statuses = grade(task['name'],item['answer'],probes)
            result[key][arm] = dict(checks=statuses, answer_sha256=digest(item['answer']),
                                    grade_s=round(monotonic()-start,6))
    return result


def retry_jobs(items, screens):
    jobs = []
    for i, task in enumerate(TASKS):
        key = task['id']
        requests = []
        for arm in ARMS[i%4:]+ARMS[:i%4]:
            item, row = items[key,arm], screens[key][arm]
            if digest(item['answer']) != row['answer_sha256']:
                raise ValueError('Changed implementation')
            failed = [pair for pair, status in zip(examples(key), row['checks'], strict=True)
                      if status!='pass']
            if failed and item['finish']=='stop' and item['answer'].strip() and permitted(item['answer']):
                raw = dict(task=task['prompt'],implementation=item['answer'],examples=failed[:2])
                requests.append([arm,RULES+correction(json.dumps(raw)),1024])
        if requests:
            jobs.append(dict(id=key, requests=requests))
    return jobs


def assess(task, item):
    text, finish = item['answer'], item['finish']
    if 'name' in task:
        tests = cases(task['id'])
        if not permitted(text):
            return dict(status='restricted',checks={'withheld':len(tests)},grade_s=0)
        result = safe_assess(task,text,finish,tests)
        if result['status']=='format':
            blocks = re.findall(r'^```(?:python|py)?[ \t]*\n(.*?)^```[ \t]*$', text, re.M|re.S)
            if len(blocks)==1 and permitted(blocks[0]):
                result['code_only'] = safe_assess(task,blocks[0],finish,tests)
        return result
    if finish!='stop':
        status = 'cutoff' if finish=='length' else 'blocked'
    elif not re.fullmatch(r'0|[1-9][0-9]*',text.strip()):
        status = 'format'
    else:
        status = 'pass' if text.strip()==str(expected(task['id'])) else 'behavior'
    return dict(status=status,checks={status:1},grade_s=0)


def score(root, health, items, screens):
    retry = retry_jobs(items,screens)
    health2, updates = checked(root/'retry',retry) if retry else (None,{})
    rows = []
    for task in TASKS+GENERAL:
        key = task['id']
        for arm in ARMS:
            original = items[key,arm]
            row = dict(id=key,arm=arm,group=task['group'],calls=original['calls'],**assess(task,original))
            if key in screens:
                row['screen'] = screens[key][arm]
                if (key,arm) in updates:
                    update = updates[key,arm]
                    row['retry'] = dict(call=update['calls'][0],**assess(task,update))
            rows.append(row)
    return dict(guard=health, retry_guard=health2, rows=rows)


def external(folder):
    rows = []
    for task, job in zip(TASKS+GENERAL,problems(),strict=True):
        path = folder/(task['id']+'.private')
        if not path.exists():
            continue
        answer = path.read_text()
        rows.append(dict(id=task['id'], task_sha256=digest(job['problem']),
                         answer_sha256=digest(answer), **assess(task,dict(answer=answer,finish='stop'))))
    return dict(rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['choices','screen','score','opus'])
    parser.add_argument('--reviewed',type=Path,required=True)
    args = parser.parse_args()
    root = args.reviewed
    if args.phase=='choices':
        result = choose(root/'pick')
    elif args.phase=='opus':
        result = external(root/'opus')
    else:
        health, items = checked(root/'solve',problems(),generate)
        file = root/'screens.json'
        if args.phase=='screen':
            screens = screen(items)
            with file.open('x') as f:
                print(json.dumps(screens,indent=2),file=f)
            jobs = retry_jobs(items,screens)
            if jobs:
                stage(root/'retry',jobs)
            print(Counter(r[0] for j in jobs for r in j['requests']))
            return
        result = score(root,health,items,json.loads(file.read_text()))
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
