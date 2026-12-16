"""Collect paired generation, request and correctness measures without raw text."""
import csv
import json
from pathlib import Path
import sys

from jetson.speed70.report import GROUPS, summary
from jetson.speed71.bundle import FRESH, groups

ORDER='ABBAAB'
SHORT=('unique','intervals','windows','groups','runs','bisect')
EDITS=('cart','events','rename_key')


def rate(rows, keys):
    data = [rows[k] for k in keys]
    total = sum(r['timings']['predicted_n'] for r in data)
    seconds = sum(r['timings']['predicted_ms'] for r in data)/1000
    wall = sum(r['total_s'] for r in data)
    return dict(tokens=total,generation_s=round(seconds,5),wall_s=round(wall,4),
                generation_tps=round(total/seconds,4),wall_tps=round(total/wall,4))


def compare(arms):
    a,b = arms['A'],arms['B']
    if set(a) != set(b) or len(a)!=32:
        raise ValueError('Unpaired task set')
    same = [k for k, row in a.items() if
            all(row[v] == b[k][v] for v in ('sha256','route','finish')) and
            all(row['timings'].get(v) == b[k]['timings'].get(v)
                for v in ('predicted_n','prompt_n','draft_n','draft_n_accepted'))]
    return dict(equal=len(same), changed=sorted(set(a)-set(same)),
                faster=[k for k in sum(GROUPS,()) if b[k]['timings']['predicted_ms']<a[k]['timings']['predicted_ms']])


def report(root, *, jobs=None, fresh=FRESH):
    if jobs is None:
        jobs = groups()
    arms = dict(A={},B={})
    guard = dict(A=[],B=[])
    for i,arm in enumerate(ORDER):
        if (root/f'{i}.exit').read_text().strip() != '0':
            raise ValueError('Incomplete run')
        rows = list(map(json.loads,(root/f'{i}.jsonl').read_text().splitlines()))
        if [r['case'] for r in rows] != [j['task'][0] for j in jobs[i//2]]:
            raise ValueError('Schedule changed')
        for row,job in zip(rows,jobs[i//2]):
            if row['timings']['cache_n'] or set(row['different'])!={
                    key for key,val in job['expected'].items()
                    if row.get(key,row['timings'].get(key))!=val}:
                raise ValueError('Recheck record')
            arms[arm][row['case']] = row
        guard[arm].extend(csv.DictReader((root/f'{i}.csv').read_text().splitlines()))
    results = compare(arms)
    for arm,rows in arms.items():
        stats = summary([rows[k] for names in zip(*GROUPS) for k in names],guard[arm])
        stats.update(short=rate(rows,SHORT),edits=rate(rows,EDITS),fresh=rate(rows,[f[0] for f in fresh]),
                     differences={k:v['different'] for k,v in rows.items() if v['different']})
        results[arm] = stats
    a,b=results['A'],results['B']
    results['gain_pct']=round(100*(b['combined']['generation_tps']/a['combined']['generation_tps']-1),3)
    results['qualifies']=(results['equal']==32 and not a['differences'] and not b['differences']
        and min(a['min_MiB'],b['min_MiB'])>=1850 and b['combined']['generation_tps']>=51
        and all(len(set(names)&set(results['faster']))>=2 for names in GROUPS)
        and all(b[group][key] > a[group][key] for group in ('original','newer','combined')
                for key in ('generation_tps','wall_tps'))
        and all(b[group]['generation_tps']>=.98*a[group]['generation_tps'] for group in ('short','edits')))
    return results


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
