"""Validate and compare the sanitized Round 56 measurements offline."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

from . import client, tasks

ROOT = Path(__file__).resolve().parents[2]/'results/2026-12-15/lab-56'
ARMS = ('local', 'model')


def require(condition):
    if not condition:
        raise ValueError('Incomplete or inconsistent Round 56 measurements')


def check_result(data, smoke=False):
    require(data['ok'] and data['smoke_passed'] and data['guard']['samples'] > 0)
    require(0 < data['guard']['peak_C'] < 75 and data['guard']['min_MiB'] >= 1200)
    expected = [(i, arm) for i in range(1 if smoke else len(client.CASES))
                for arm in (ARMS if i % 2 else ARMS[::-1])]
    require([(r['case'], r['arm']) for r in data['runs']] == expected)
    for run in data['runs']:
        steps = run['steps']
        require(set(steps) == set(client.STEPS))
        require(steps['initial']['calls'][0]['fresh'] == (25000 if run['case'] else 1024))
        require(steps['initial']['calls'][0]['reused'] == 0)
        require(run['total_s'] >= run['detour_s'] == steps['combined']['detour_s'])
        for key, row in steps.items():
            route = key in ('side', 'main_return', 'side_return')
            require(('correct_route' in row) == route)
            require(len(row['calls']) == 1 + (route and run['arm']=='model')
                    - (row['choice']=='ask'))
            check_calls(row)
    if smoke:
        return
    require([(r['case'], r['active'], r['arm']) for r in data['pairs']] ==
            [(i, active, arm) for i in range(len(tasks.PAIRS)) for active in (False, True)
             for arm in (ARMS[::-1] if (i+active)%2 else ARMS)])
    require([(r['name'], r['arm']) for r in data['repairs']] ==
            [(task[0], arm) for i, task in enumerate(tasks.REPAIRS)
             for arm in tasks.ARMS[i%3:]+tasks.ARMS[:i%3]])
    for row in data['pairs'] + data['repairs']:
        check_calls(row)
        require(all(c['reused'] == 0 for c in row['calls']))
        require(len(row['calls']) == 1 + (row['arm'] not in ('local', 'direct'))
                - (row.get('choice') == 'ask'))


def check_calls(row):
    require(row['grade'] in ('pass','clarify','format','value','rule','cutoff'))
    elapsed = row.get('elapsed_s', row.get('step_s'))
    require(elapsed >= sum(c['wall_s'] for c in row['calls']))
    for call in row['calls']:
        require(call['finish'] in ('length','stop') and call['generated'] > 0)
        require(call['wall_s'] >= call['first_s'] >= 0 and call['fresh'] > 0)


def metrics(rows, seconds):
    calls = [c for r in rows for c in r['calls']]
    grades = Counter(r['grade'] for r in rows)
    return dict(tasks=len(rows), calls=len(calls), grades=dict(grades),
                elapsed_s=round(seconds, 3), verified_per_hour=round(3600*grades['pass']/seconds, 1),
                fresh=sum(c['fresh'] for c in calls), reused=sum(c['reused'] for c in calls),
                generated=sum(c['generated'] for c in calls))


def routes(rows):
    decisions = [r for r in rows if 'correct_route' in r]
    return dict(decisions=len(decisions), minimum_context=sum(r['correct_route'] for r in decisions),
                missed_evidence=sum(not r['retained'] for r in decisions),
                choices=dict(Counter(r['choice'] for r in decisions)))


def history(runs):
    rows = [r['steps'][name] for r in runs for name in client.STEPS]
    comparison = metrics(rows, sum(r['total_s'] for r in runs))
    def middle(values):
        return round(median(values), 3)
    comparison.update(routes(rows), median_total_s=middle(r['total_s'] for r in runs),
                      median_detour_s=middle(r['detour_s'] for r in runs),
                      median_direct_s=middle(r['steps']['direct']['step_s'] for r in runs))
    comparison['returns'] = {}
    for name in ('main_return','side_return','combined'):
        steps = [r['steps'][name] for r in runs]
        comparison['returns'][name] = dict(
            passed=sum(s['grade']=='pass' for s in steps),
            through_s=middle(s['detour_s'] for s in steps),
            first_text_s=middle(s['detour_s']-s['step_s']+s['first_s'] for s in steps))
    return comparison


def compare(full, smoke):
    check_result(full)
    check_result(smoke, True)
    out = dict(guard=full['guard'], smoke={}, history={}, constraints={}, wording={})
    runs = {}
    for arm in ARMS:
        out['smoke'][arm] = history([r for r in smoke['runs'] if r['arm']==arm])
        runs[arm] = [r for r in full['runs'] if r['case'] and r['arm']==arm]
        out['history'][arm] = history(runs[arm])
        pairs = [r for r in full['pairs'] if r['arm']==arm]
        summary = metrics(pairs, sum(r['elapsed_s'] for r in pairs))
        summary.update(routes(pairs))
        summary['with_rule'] = sum(r['active'] and r['grade']=='pass' for r in pairs)
        summary['without_rule'] = sum(not r['active'] and r['grade']=='pass' for r in pairs)
        summary['both_correct'] = sum(a['grade']==b['grade']=='pass'
                                      for a, b in zip(pairs[::2], pairs[1::2]))
        out['constraints'][arm] = summary

    out['wording'] = wording(full['repairs'])
    return out


def wording(repairs):
    out = {}
    solved = {}
    for arm in tasks.ARMS:
        rows = [r for r in repairs if r['arm']==arm]
        summary = metrics(rows, sum(r['elapsed_s'] for r in rows))
        summary['preparation_cutoffs'] = sum(c['finish']=='length' for r in rows for c in r['calls'][:-1])
        summary['preparation_model_s'] = round(sum(c['wall_s'] for r in rows for c in r['calls'][:-1]), 3)
        solved[arm] = {r['name'] for r in rows if r['grade']=='pass'}
        summary['gained'] = sorted(solved[arm] - solved['direct'])
        summary['lost'] = sorted(solved['direct'] - solved[arm])
        out[arm] = summary
    return out


def budget(data, full):
    require(data['ok'] and data['smoke_passed'] and data['solver_cap']==384)
    require(data['guard']['samples'] > 0 and 0 < data['guard']['peak_C'] < 75
            and data['guard']['min_MiB'] >= 1200)
    repairs = data['repairs']
    require(len(repairs)==len(full['repairs'])==27)
    for a,b in zip(full['repairs'],repairs):
        require((a['name'],a['arm']) == (b['name'],b['arm']))
        check_calls(b)
        require(len(a['calls'])==len(b['calls']))
        for i,(x,y) in enumerate(zip(a['calls'], b['calls'])):
            require(y['reused']==0 and y['fresh']==x['fresh'])
            require(y['generated'] <= (384 if i==len(a['calls'])-1 else 128))
            if i<len(a['calls'])-1:
                require(y['generated']==x['generated'] and y['finish']==x['finish'])
    return dict(guard=data['guard'], wording=wording(repairs))


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1]!='--budget' else ROOT
    full = json.loads((path/'full.json').read_text())
    if '--budget' in sys.argv:
        summary = budget(json.loads((path/'budget.json').read_text()), full)
    else:
        summary = compare(full, json.loads((path/'smoke.json').read_text()))
    print(json.dumps(summary, indent=2, sort_keys=True))
