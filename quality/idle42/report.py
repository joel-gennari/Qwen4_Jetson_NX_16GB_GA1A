"""Replay the public grades. Optional comparison against private Round 39 replies."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

from quality.idle41.fixtures import CASES
from quality.projects39.tasks import TASKS

OUT = Path('results/2026-12-13/lab-42')


def prior(root):
    sys.path.insert(0,'chat')
    try:
        from idle_checks import inspect_answer
    finally:
        sys.path.pop(0)
    public = json.loads((OUT.parent/'lab-39/run.json').read_text())['rows']
    answers = {}
    for block in range(3):
        stem = root/f'boost{block}'
        rows = [r for r in public if r.get('engine')=='boost' and r['block']==block]
        texts = map(json.loads,stem.with_suffix('.private').read_text().splitlines())
        for row,text in zip(rows,texts,strict=True):
            if sha256(text.encode()).hexdigest()!=row['answer_sha256']:
                raise ValueError('Wrong response')
            if row['stage']=='raw':
                answers[row['name']] = text
    findings = {name:bool(inspect_answer(question,answers[name])) for name,question,_ in TASKS}
    return dict(Counter(('correct' if row['grade']=='pass' else 'incorrect')+
                        ('_flagged' if findings[row['name']] else '_quiet') for row in public
                        if row.get('engine')=='boost' and row['stage']=='raw'))


def collect(root, private):
    with (root/'guard.csv').open() as stream:
        samples = list(csv.DictReader(stream))
    peak = max(float(row['max_C']) for row in samples)
    free = min(int(row['available_MiB']) for row in samples)
    if peak>=75 or free<1200:
        raise ValueError('Guard threshold')
    rows = list(map(json.loads,(root/'rows.jsonl').read_text().splitlines()))
    return dict(max_C=peak,min_MiB=free,samples=len(samples),rows=rows,prior=prior(private))


def summarize(data):
    rows = data['rows']
    if [r['name'] for r in rows]!=[c[0] for c in CASES[16:]]:
        raise ValueError('Incomplete run')
    if any(r['flag']!=('focused' in r) or 'manual' not in r for r in rows):
        raise ValueError('Unexpected selection')
    result = {}
    initial = {r['name'] for r in rows if r['initial']=='pass'}
    for arm in ('manual','focused'):
        calls = [r[arm] for r in rows if arm in r]
        grades = {r['name']:r[arm]['grade'] if arm in r else r['initial'] for r in rows}
        solved = {k for k,value in grades.items() if value=='pass'}
        result[arm] = dict(solves=len(solved),calls=len(calls),grades=Counter(grades.values()),
                           statuses=Counter(c['status'] for c in calls),
                           seconds=round(sum(c['seconds'] for c in calls),2),
                           gains=sorted(solved-initial),losses=sorted(initial-solved),passed=sorted(solved))
    result['initial']=sorted(initial)
    result['lost_manual_solves']=sorted(set(result['manual']['passed'])-set(result['focused']['passed']))
    result['prior']=data['prior']
    return result


if __name__=='__main__':
    if len(sys.argv)==3:
        data = collect(Path(sys.argv[1]),Path(sys.argv[2]))
        summarize(data)
        (OUT/'run.json').write_text(json.dumps(data,indent=2)+'\n')
    else:
        data = json.loads((OUT/'run.json').read_text())
    print(json.dumps(summarize(data),indent=2))
