"""Recompute policy scores and paired gains from public measurements only."""
from collections import Counter
import json
from pathlib import Path


OUT = Path(__file__).resolve().parents[2]/'results/2026-12-14/lab-49'


def load(name):
    return json.loads((OUT/(name+'.json')).read_text())


def summary():
    votes = load('choose')['rows']
    controls = {(r['id'], r['arm']): r for r in load('controls')['rows']}
    full = load('full')
    full_scores = {r['id']: r for r in full['results']}
    extra = {(r['id'], r['arm']): r for r in full['batch']['rows']}
    totals = {}
    for split in ('dev', 'fresh'):
        study = load(split)
        first = {(r['id'], r['arm']): r for r in study['first']['rows']}
        checks = {r['id']: r for r in study['verification']['rows']}
        policies = {}
        routes = Counter()
        for task in study['results']:
            k = task['id']
            choices = [r for r in votes if r['id'] == k]
            assert len(choices) == 2
            routes['local'] += task['local'] == task['expected']
            routes['consensus'] += task['selected'] == task['expected']
            routes['disagree'] += choices[0]['label'] != choices[1]['label']
            routes['invalid'] += sum(r['label'] == 'invalid' for r in choices)
            for vote in choices:
                routes['menu' + vote['arm']] += vote['label'] == task['expected']

            def add(name, failures, rows):
                policy = policies.setdefault(name, dict(passed=0, failures=[], calls=0,
                                                        generated=0, inputs=0, seconds=0.0))
                policy['passed'] += int(not failures)
                if failures:
                    policy['failures'].append(k)
                for r in rows:
                    policy['calls'] += 1
                    policy['generated'] += r['predicted_n']
                    policy['inputs'] += r['prompt_n']
                    policy['seconds'] += r['wall_s']

            for name, attempt in task['attempts'].items():
                if name == 'review':
                    continue
                first_call = first[k, attempt['request']]
                cost = [first_call] + (choices if name in ('model', 'adaptive') else [])
                add(name, attempt['failures'], cost)
                if name in ('model', 'adaptive'):
                    for method in ('review', 'ordinary'):
                        ordinary = controls[k, 'ordinary']
                        if name == 'model':
                            failures = full_scores[k][method]
                        else:
                            failures = (task['attempts']['review']['failures'] if method == 'review'
                                        else ordinary['failures'])
                        if name == 'model' and not full_scores[k]['reused']:
                            check = extra[k, method]
                        else:
                            check = checks[k] if method == 'review' else ordinary
                        add(name+'_'+method, failures, cost + [check])
            reminder = controls[k, 'format']
            add('format', reminder['failures'], [reminder])
        for policy in policies.values():
            policy['seconds'] = round(policy['seconds'], 2)
        totals[split] = dict(routes=dict(routes), policies=policies)
    return totals


if __name__ == '__main__':
    print(json.dumps(summary(), indent=2))
