"""Post hoc F2 control and sensitivity to an unspecified absence convention."""
import argparse
import json
from pathlib import Path
from time import monotonic

from quality.decomp45.prepare import build, digest
from quality.decomp45.report import summary
from quality.decomp45.solve import correction
from quality.grade import grade
from quality.public32.prepare import RULES
from .cases import cases, examples
from .collect import UNSAFE_ROTOR, checked, safe_assess
from .extra import generate as extended
from .prepare import jobs
from .tasks import TASKS


def controls(first):
    screens = {}
    for task in TASKS:
        key = task['id']
        item = first[key,'F']
        if item['finish'] != 'stop' or digest(item['answer']) == UNSAFE_ROTOR:
            raise ValueError('Review the F bank before use')
        start = monotonic()
        checks = grade(task['name'],item['answer'],examples(key))
        screens[key] = dict(checks=checks, grade_s=round(monotonic()-start,6),
                            answer_sha256=digest(item['answer']))
    return screens


def requests(first, screens):
    batch = []
    for task in TASKS:
        key = task['id']
        data = screens[key]
        answer = first[key, 'F']['answer']
        if digest(answer) != data['answer_sha256']:
            raise ValueError('F answer changed since screening')
        failed = [pair for pair, status in zip(examples(key), data['checks'], strict=True)
                  if status != 'pass']
        if failed:
            raw = dict(task=task['prompt'], implementation=answer, examples=failed[:2])
            batch.append(dict(id=key, requests=[['F2', RULES+correction(json.dumps(raw)), 1024]]))
    return batch


def alternative(task, text):
    tests = cases(task['id'])
    absent = [[args, None] for args, result in tests if result == 0]
    regular = grade(task['name'],text,tests)
    other = iter(grade(task['name'],text,absent))
    passed = 0
    for (_, result), status in zip(tests, regular, strict=True):
        alt = next(other) if result == 0 else None
        passed += status == 'pass' or alt == 'pass'
    return passed


def evaluate(root, primary, first, screens):
    health, revised = checked(root/'longretry',requests(first,screens))
    rows = []
    tasks = {t['id']:t for t in TASKS}
    sources = first | checked(root/'extra', jobs(), extended)[1]
    retry = json.loads((root/'retry/jobs.json').read_text())
    sources.update(checked(root/'retry',retry)[1])
    sources.update(revised)
    for key, task in tasks.items():
        original = first[key,'F']
        item = revised.get((key,'F2'),original)
        trace = original['calls'] + (item['calls'] if item is not original else [])
        result = safe_assess(task,item['answer'],item['finish'],cases(key))
        result['grade_s'] = round(result['grade_s']+screens[key]['grade_s'],6)
        rows.append(dict(id=key,group=task['group'],arm='F2',calls=trace,**result))
    counts = {}
    for row in primary['rows']+rows:
        arm, key = row['arm'], row['id']
        stats = counts.setdefault(arm,dict(strict=0,other_ten=0,either=0,adjusted={}))
        ok = row['status'] == 'pass'
        stats['strict'] += ok
        if key not in ('gradient','locker'):
            stats['other_ten'] += ok
        elif not ok:
            item = sources.get((key,arm),sources.get((key,arm[0])))
            if not item or digest(item['answer']) != row['calls'][-1]['answer_sha256']:
                raise ValueError('Unmatched response')
            passes = alternative(tasks[key],item['answer'])
            stats['adjusted'][key] = passes
            ok = passes == 84
        stats['either'] += ok
    return dict(guard=health, screens=screens, rows=rows, totals=summary(dict(rows=rows)), sensitivity=counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed',type=Path,required=True)
    parser.add_argument('--primary',type=Path)
    args = parser.parse_args()
    root = args.reviewed
    first = checked(root/'first',jobs())[1]
    file = root/'longscreen.json'
    if args.primary:
        result = evaluate(root,json.loads(args.primary.read_text()),first,json.loads(file.read_text()))
        print(json.dumps(result,indent=2))
    else:
        screens = controls(first)
        with file.open('x') as f:
            print(json.dumps(screens,indent=2),file=f)
        batch = requests(first,screens)
        build(root/'longretry',batch)
        print([r['id'] for r in batch])
