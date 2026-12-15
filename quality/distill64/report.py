"""Check private runs against the exact requests and export content-free scores."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

from quality.clarify31.report import guard
from quality.review27.client import digest
from .prepare import cases, jobs
from .workflow import fingerprint, run, blocked

OUT = Path('results/2026-12-15/lab-64')
ARMS = ('direct','distilled','both','ideal')


def grade(answer, finish, expected):
    if finish != 'stop':
        return 'cutoff'
    text = answer.strip()
    if text == expected:
        return 'pass'
    for left, right in [('"','"'), ("'", "'"), ('`','`'), ('**','**'), ('','.'),
                        ('```\n','\n```'), ('```json\n','\n```')]:
        if text == left + expected + right:
            return 'format'
    return 'wrong'


def collect(root, split, *, expected=None, dispatch=run):
    if expected is None:
        expected = list(jobs(split))
    health = guard(root)
    if json.loads((root/'jobs.json').read_text()) != expected:
        raise ValueError('Changed job list')
    rows = map(json.loads, (root/'rows.jsonl').read_text().splitlines())
    answers = map(json.loads, (root/'answers.private').read_text().splitlines())
    records = iter(zip(rows, answers, strict=True))
    results = []
    for case, job in zip(cases(split), expected, strict=True):
        calls = {}

        def replay(stage, body):
            row, text = next(records)
            if (row['stage'] != stage or row['id'] != case['id']
                    or row['prompt_sha256'] != fingerprint(body) or row['answer_sha256'] != digest(text)
                    or row['budget'] != body['reasoning_budget_tokens']
                    or not row['thought'] or row['cache_n'] != 0 or row['wall_s'] <= 0
                    or row['finish'] not in ('length','stop') or row['prompt_n'] <= 0
                    or not 0 < row['predicted_n'] <= body['max_tokens']):
                raise ValueError('Invalid call or telemetry')
            if stage == 'interpret':
                row['words'] = len(text.split())
                row['anchors_found'] = sum(s.lower() in text.lower() for s in case['anchors'])
                row['anchors'] = len(case['anchors'])
                row['blocked'] = blocked(text, row['finish'])
            else:
                row['grade'] = grade(text, row['finish'], case['expected'])
            calls[stage] = row
            return text, row['finish']

        dispatch(job, replay)
        results.append(dict(id=case['id'], calls=calls))
    if next(records, None) is not None:
        raise ValueError('Unexpected extra call')
    return dict(guard=health, results=results)


def summary(data, arms=ARMS):
    tasks = {r['id']: r['calls'] for r in data['results']}
    direct = {k for k, calls in tasks.items() if calls['direct']['grade'] == 'pass'}
    notes = [calls['interpret'] for calls in tasks.values()]
    result = dict(tasks=len(tasks), guard=data['guard'],
                  calls=sum(map(len, tasks.values())),
                  routes=dict(Counter(c['route'] for calls in tasks.values() for c in calls.values())),
                  interpretation=dict(
                      blocked=sum(n['blocked'] for n in notes),
                      cutoffs=sum(n['finish'] == 'length' for n in notes),
                      median_words=median(n['words'] for n in notes),
                      median_s=round(median(n['wall_s'] for n in notes), 3),
                      anchors_found=sum(n['anchors_found'] for n in notes),
                      anchors=sum(n['anchors'] for n in notes)))
    for arm in arms:
        answers = [c[arm] for c in tasks.values() if arm in c]
        grades = {k:c.get(arm, {}).get('grade','blocked') for k,c in tasks.items()}
        passed = {k for k, g in grades.items() if g == 'pass'}
        calls = answers + (notes if arm in ('distilled','both') else [])
        seconds = sum(r['wall_s'] for r in calls)
        result[arm] = dict(solved=len(passed), counts=dict(Counter(grades.values())),
                           gained=sorted(passed-direct), lost=sorted(direct-passed),
                           solver_tokens=sum(r['prompt_n'] for r in answers),
                           all_input_tokens=sum(r['prompt_n'] for r in calls),
                           output_tokens=sum(r['predicted_n'] for r in calls),
                           request_s=round(seconds,3), verified_per_hour=round(3600*len(passed)/seconds,1))
    return result


if __name__ == '__main__':
    if len(sys.argv) == 3:
        split, root = sys.argv[1:]
        data = collect(Path(root), split)
        with (OUT/(split+'.json')).open('x') as f:
            print(json.dumps(data, indent=2), file=f)
        print(json.dumps(summary(data), indent=2))
    elif len(sys.argv) == 1:
        from . import reminder
        all_runs = {s:summary(json.loads((OUT/(s+'.json')).read_text()))
                    for s in ('smoke','dev','confirm')}
        for name in ('dev','confirm'):
            key = name + '-reminder'
            all_runs[key] = reminder.summary(name, json.loads((OUT/(key+'.json')).read_text()))
        print(json.dumps(all_runs, indent=2))
    else:
        raise SystemExit('Supply SPLIT WORKDIR to collect, or no arguments to replay.')
