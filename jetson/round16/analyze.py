"""Analyze the frozen comparison. Only --reviewed grades independent, reviewed replies."""
import argparse
import csv
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import sys

from trial16 import DEPTH, LIBS, ORDER, ROOT, SIGNATURES, TASKS, requests
from report import pooled, rounded

sys.path.insert(0, str(ROOT))
from quality.round16.fixtures import FIXTURES
from quality.round16.score import score
from quality.round16.holdout import HOLDOUT

DIGESTS = {'A': '3578fca9170e5dff281c1f3261f6ee7d44de0c6add0694f16c3e6fc58228d7b7',
           'B': 'b7f778a555eda9da8934b5388cf967559e2fe87ca9dc456d1027deab43851b6a'}
FINAL_TEMPLATE = 'e9165772821a9afcdfbf177b32e0dcce2693e5161059effa867ed9ddafb1b976'
TEMPLATE = '18a5f6e06e1eb2794eeb2415ec6b99c5afd23414c3593131a7507a89a2f8eeb6'
ORIGINAL = ('stock','tiles','sphere')
NEWER = tuple(SIGNATURES)
QUALITY = [t[0] for t in TASKS]


def quality_names(rows):
    return QUALITY + [task[0] for task in HOLDOUT if task[0] in rows]


def lines(path):
    return list(map(json.loads, path.read_text().splitlines()))


def check(test, label):
    if not test:
        raise ValueError(label)


def validate(row, arm, task, edit):
    t = row['timings']
    name = task[0]
    draft, accepted = t.get('draft_n',0), t.get('draft_n_accepted',0)
    check(('draft_n' in t) == ('draft_n_accepted' in t) and t['prompt_n']>0
          and 0 <= accepted <= min(draft,t['predicted_n']), 'tokens '+name)
    check(row['case'] == name and row['arm'] == arm and row['gpu'] == LIBS[arm]
          and row['depth'] == DEPTH[arm] and row['route'] == ('edits' if edit else 'coding')
          and 'answer' not in row and row['finish'] in ('length','stop')
          and 0 < t['predicted_n'] <= task[2] and t['cache_n'] == 0
          and 0 < row['first_s'] <= row['total_s'] and isfinite(row['total_s'])
          and 0 < t['predicted_ms'] / 1000 <= row['total_s'] + 0.0001, name)


def load(out, screen=False):
    final = (out/'template.sha256').read_text().split()[0] == FINAL_TEMPLATE
    confirm = (out/'holdout.sha256').exists()
    check(confirm == (final and not screen), 'confirmation needs holdout')
    if confirm:
        check((out/'holdout.sha256').read_text().split()[0] ==
              sha256((ROOT/'quality/round16/holdout.py').read_bytes()).hexdigest(), 'holdout identity')
    indices = [1] if screen else list(range(6))
    check((out/'mode').read_text().strip() == ('screen' if screen else 'compare')
          and (out/'exit').read_text().strip() == '0'
          and (out/'template.sha256').read_text().split()[0] == (FINAL_TEMPLATE if final else TEMPLATE), 'trial identity')
    hashes = [f'{i} {ORDER[i][0]} verified {DIGESTS[ORDER[i][0]]}' for i in indices]
    check((out/'libraries.txt').read_text().splitlines() == hashes, 'loaded libraries')
    rows = {a:{} for a in LIBS}
    telemetry = {a:[] for a in LIBS}
    for i in indices:
        a = ORDER[i][0]
        check((out/f'{i}.exit').read_text().strip() == '0', 'guard exit')
        with (out/f'{i}.csv').open() as f:
            samples = list(csv.DictReader(f))
        check(samples and all(0 < float(s['max_C']) < 75 and int(s['available_MiB']) >= 1200
                              for s in samples), 'telemetry')
        telemetry[a].extend(samples)
        for row, (task, edit) in zip(lines(out/f'{i}.jsonl'), requests(i, screen, confirm), strict=True):
            validate(row, a, task, edit)
            rows[a][task[0]] = row
    if screen:
        checks = (out/'template-check.txt').read_text().splitlines()
        check(len(set(checks))==len(checks)==15 and all(c.endswith(' ok') for c in checks),
              'template rendering')
        review = json.loads((out/'review.json').read_text())
        quota = rows['B']['quota']
        check(review['case']=='quota' and review['passed'] is True and review['sha256']==quota['sha256']
              and quota['signature'] and quota['syntax'] and rows['B']['check_calendar']['correct']
              and all(r['finish']=='stop' for r in rows['B'].values()), 'screen review')
    return rows, telemetry


def grade_reviewed(rows, private):
    grades = {}
    for arm in LIBS:
        grades[arm] = {}
        for item, name in zip(lines(private/f'{arm}.quality'), quality_names(rows[arm]), strict=True):
            row = rows[arm][name]
            check(item['case'] == name and item['finish'] == row['finish']
                  and sha256(item['answer'].encode()).hexdigest() == row['sha256'], name)
            grades[arm][name] = dict(sha256=row['sha256'], **score(name,item['answer'],row['finish']))
    return grades


def measure(rows, names):
    subset = [rows[k] for k in names]
    total = pooled(subset)
    draft = sum(r['timings'].get('draft_n',0) for r in subset)
    accepted = sum(r['timings'].get('draft_n_accepted',0) for r in subset)
    return dict(total, first_s=[r['first_s'] for r in subset],
                acceptance_pct=100*accepted/draft if draft else None)


def summarize(rows, samples, grades):
    names = quality_names(rows)
    short = [k for k,r in rows.items() if k not in ORIGINAL+NEWER and k not in names
             and r['route']=='coding' and not k.startswith('check_')]
    edits = [k for k,r in rows.items() if r['route']=='edits']
    check(len(short)==6 and len(edits)==3, 'short groups')
    for name in names:
        g = grades[name]
        check(g['sha256']==rows[name]['sha256'] and g['total']==(len(FIXTURES[name]) if name in FIXTURES else 1)
              and g['solved']==(g['passed']==g['total']) and sum(g['counts'].values())==g['total']
              and g['passed']==g['counts'].get('pass',0), name)
    return dict(peak_C=max(float(x['max_C']) for x in samples),
                min_MiB=min(int(x['available_MiB']) for x in samples),
                original=measure(rows,ORIGINAL), newer=measure(rows,NEWER),
                combined=measure(rows,ORIGINAL+NEWER), short=measure(rows,short), edits=measure(rows,edits),
                edit_matches=sum(rows[k]['reference_ast'] for k in edits),
                signatures=sum(rows[k]['signature'] for k in NEWER),
                json_pass=sum(rows['check_'+k]['correct'] is True for k in NEWER),
                cutoffs=[k for k,r in rows.items() if r['finish']=='length'],
                syntax_misses=[k for k,r in rows.items() if r.get('syntax') is False and r['finish']=='stop'],
                function_checks=sum(grades[k]['passed'] for k in FIXTURES),
                solved=[k for k in names if grades[k]['solved']],
                quality_failures={k:grades[k]['status'] for k in names if not grades[k]['solved']})


def decision(arms, rows, grades):
    a,b = arms['A'], arms['B']
    def change(group, key):
        return 100*(b[group][key]/a[group][key]-1)
    def speed(r):
        return r['timings']['predicted_n']/r['timings']['predicted_ms']
    wins = {group:sum(speed(rows['B'][k])>speed(rows['A'][k]) for k in names)
            for group,names in [('original',ORIGINAL),('newer',NEWER)]}
    groups = ('original','newer','combined','short','edits')
    generation = {g:change(g,'tps') for g in groups}
    wall = {g:change(g,'wall_tps') for g in groups}
    formats = {'parse','signature','unsupported','malformed_json','wrong_json_type'}
    def failures(arm):
        return {k for k,g in grades[arm].items() if formats.intersection(g['counts'])}
    shared = sorted(set(a['solved']) & set(b['solved']))
    gates = dict(speed=all(generation[g]>=1 and wall[g]>0 and wins[g]>=2 for g in wins),
                 short=min(generation['short'],generation['edits'])>=-2,
                 memory=min(a['min_MiB'],b['min_MiB'])>=1850,
                 contracts=b['edit_matches']==b['signatures']==b['json_pass']==3
                           and all(rows['B'][k]['finish']=='stop' for k in NEWER+tuple('check_'+n for n in NEWER)),
                 stops=set(b['cutoffs'])<=set(a['cutoffs']) and not b['syntax_misses'],
                 quality='allowed' in b['solved'] and set(a['solved'])<=set(b['solved'])
                         and failures('B')<=failures('A'))
    return dict(generation_pct=generation, wall_tps_pct=wall, faster_cases=wins,
                shared_solve_wall_s={arm:sum(rows[arm][k]['total_s'] for k in shared) for arm in LIBS},
                gates=gates, passed=all(gates.values()))


def report(out, reviewed=None):
    screen = load(out.parent/'screen', True)[0]['B']
    check((out.parent/'screen/template.sha256').read_text().split()[0]
          == (out/'template.sha256').read_text().split()[0], 'screen template')
    rows, telemetry = load(out)
    for key in ('quota','check_calendar'):
        check(screen[key]['sha256']==rows['B'][key]['sha256'], 'screen replay '+key)
    file = out/'grades.json'
    if reviewed:
        grades = grade_reviewed(rows,reviewed)
        with file.open('x') as f:
            print(json.dumps(grades,indent=2),file=f)
    else:
        grades = json.loads(file.read_text())
    arms = {k:summarize(rows[k],telemetry[k],grades[k]) for k in LIBS}
    return dict(arms=arms, comparison=decision(arms,rows,grades))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--reviewed',type=Path,help='Private directory of reviewed quality replies only')
    args = parser.parse_args()
    print(json.dumps(rounded(report(args.directory,args.reviewed)),indent=2))
