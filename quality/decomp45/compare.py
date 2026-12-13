"""Paired analysis of public grades. No solver, private answers or device required."""
from collections import Counter
import json
from pathlib import Path

from .report import summary
from .tasks import TASKS
from .holdout import TASKS as SECOND

OUT = Path('results/2026-12-14/lab-45')


def compare(rows, tasks, arms):
    keys = {t['id'] for t in tasks}
    groups = {t['id']:t['group'] for t in tasks}
    records = [r for r in rows if r['id'] in keys and r['arm'] in arms]
    by_key = {(r['id'],r['arm']):r for r in records}
    if len(records)!=len(by_key) or set(by_key)!={(k,a) for k in keys for a in arms}:
        raise ValueError('Incomplete paired results')
    for (key,arm),row in by_key.items():
        if (row['group']!=groups[key] or sum(row['checks'].values())!=84
                or (row['checks'].get('pass')==84)!=(row['status']=='pass')):
            raise ValueError('Inconsistent grade')
        base = by_key[key,'A']['calls'][0]['prompt_sha256']
        if arm in 'BEF' and row['calls'][-1]['prompt_sha256']!=base:
            if arm!='B' or row['calls'][0]['decision']!='ask':
                raise ValueError('Changed original')
        if arm=='H' and row['calls'][:2]!=by_key[key,'C']['calls']:
            raise ValueError('Review cost mismatch')
        if arm=='D' and row['calls'][0]['prompt_sha256']!=by_key[key,'C']['calls'][0]['prompt_sha256']:
            raise ValueError('Different planning request')
    outcomes = summary(dict(rows=records))
    for arm in arms:
        items = [by_key[k,arm] for k in sorted(keys)]
        outcomes[arm]['failed_checks'] = dict(sum((Counter(r['checks']) for r in items), Counter()))
        outcomes[arm]['failed_checks'].pop('pass',None)
        if arm in 'CD':
            sizes = [r['calls'][0]['words'] for r in items]
            outcomes[arm]['plan_words'] = dict(min=min(sizes), max=max(sizes),
                                              over_100=sum(w>100 for w in sizes))
        if arm=='B':
            outcomes[arm]['decisions'] = dict(Counter(r['calls'][0]['decision'] for r in items))

    pairs = {}
    for a,b in ('AB','AC','AD','CD','CE','DE','AF','CF','FG','CH','FH'):
        if a not in arms or b not in arms:
            continue
        changes = Counter()
        for k in sorted(keys):
            before, after = by_key[k,a], by_key[k,b]
            if before['calls'][-1]['answer_sha256']==after['calls'][-1]['answer_sha256']:
                changes['identical'] += 1
            if before['status']=='pass':
                changes['both' if after['status']=='pass' else 'lost'] += 1
            else:
                changes['gained' if after['status']=='pass' else 'neither'] += 1
        pairs[a+'->'+b] = dict(changes)
    return dict(arms=outcomes, pairs=pairs)


def all_runs():
    runs = {name:json.loads((OUT/f'{name}.json').read_text())
            for name in ('first','second','budget','review')}
    rows = [r for run in runs.values() for r in run['rows']]
    calls = [c for r in rows for c in (r['calls'][-1:] if r['arm']=='H' else r['calls'])
             if 'wall_s' in c]
    return dict(first=compare(rows,TASKS,'ABCDEFH'), second=compare(rows,SECOND,'ABCDEFGH'),
                pooled=compare(rows,TASKS+SECOND,'ABCDEFH'),
                live=dict(requests=len(calls), qwen_s=round(sum(c['wall_s'] for c in calls),3),
                          routes=dict(Counter(c['route'] for c in calls)),
                          max_C=max(run['guard']['max_C'] for run in runs.values()),
                          min_MiB=min(run['guard']['min_MiB'] for run in runs.values())))


if __name__ == '__main__':
    print(json.dumps(all_runs(),indent=2))
