"""Replay the whole comparison from non-executable grades and timing records."""
from collections import Counter
import json
from pathlib import Path

from quality.decomp45.prepare import digest
from quality.plan46.report import paired
from .general import GENERAL
from .pilot import OUT, summarize
from .prepare import problems
from .strategies import ARMS
from .tasks import TASKS

LABELS = ARMS + ('pick','reverse')


def unique(rows, key):
    items = {key(r):r for r in rows}
    if len(items)!=len(rows):
        raise ValueError('Duplicate record')
    return items


def tally(stats, attempts):
    calls = [call for row in attempts for call in row['calls']]
    tokens = sum(c['predicted_n'] for c in calls)
    generation = sum(c['predicted_ms'] for c in calls)
    wall = sum(c['wall_s'] for c in calls)
    grading = sum(row['grading'] for row in attempts)
    stats.update(requests=len(calls), tokens=tokens, generation_tps=round(1000*tokens/generation,2),
                 request_s=round(wall,3), grade_s=round(grading,3),
                 solved_per_hour=round(3600*stats['solved']/(wall+grading),1),
                 cutoffs=sum(c['finish']=='length' for c in calls))


def attempt(records, choices, key, label, retry):
    call = []
    if label in ('pick','reverse'):
        decision = choices[key][label]
        call.append(decision['call'])
        label = decision['pick']
    item = records[key,label]
    call.extend(item['calls'])
    grading = 0
    if retry:
        grading = item['screen']['grade_s']
        if 'retry' in item:
            item = item['retry']
            call.append(item['call'])
    return dict(status=item['status'],calls=call,grading=grading+item['grade_s'])


def table(tasks, records, choices, web, retry=False):
    keys = [t['id'] for t in tasks]
    workflows, solved = {}, {}
    for label in LABELS:
        rows = [attempt(records,choices,k,label,retry) for k in keys]
        solved[label] = {k for k,r in zip(keys,rows) if r['status']=='pass'}
        stats = dict(solved=len(solved[label]),total=len(keys),
                     failures={k:r['status'] for k,r in zip(keys,rows) if r['status']!='pass'})
        tally(stats,rows)
        workflows[label] = stats
    direct, plan = solved['DIRECT'],solved['PLAN']
    decisive = direct ^ plan
    diagnostic = dict(only_direct=sorted(direct-plan),only_plan=sorted(plan-direct),
                      ceiling=len(direct|plan), both_fail=sorted(set(keys)-direct-plan),
                      changed_order=[k for k in keys if choices[k]['pick']['pick']!=choices[k]['reverse']['pick']])
    for label in ('pick','reverse'):
        diagnostic[label] = dict(chosen=dict(Counter(choices[k][label]['pick'] for k in keys)),
            invalid=[k for k in keys if not choices[k][label]['valid']],
            correct_when_different=len(decisive & solved[label]),decisive=len(decisive))
    comparisons = {a+' to '+b:paired(solved[a],solved[b])
                   for a in ARMS[:3] for b in ('pick','CUSTOM')}
    result = dict(workflows=workflows, routing=diagnostic, comparisons=comparisons)
    if not retry:
        matched = set(keys) & set(web)
        passed = {k for k in matched if web[k]['status']=='pass'}
        result['opus'] = dict(solved=len(passed),matched=len(matched),missing=sorted(set(keys)-matched),
            failures={k:web[k]['status'] for k in sorted(matched-passed)},
            by_workflow={a:dict(qwen_only=sorted((s & matched)-passed),
                                opus_only=sorted(passed-s),both=len(s & passed),
                                neither=sorted(matched-passed-s)) for a,s in solved.items()})
    return result


def replay(run, decisions, opus):
    records = unique(run['rows'],lambda r:(r['id'],r['arm']))
    web = unique(opus['rows'],lambda r:r['id'])
    choices = decisions['rows']
    keys = {t['id'] for t in TASKS+GENERAL}
    if (len(keys)!=24 or set(choices)!=keys or set(records)!={(k,a) for k in keys for a in ARMS}
            or set(web)-keys):
        raise ValueError('Task mismatch')
    for job in problems():
        key = job['id']
        if key in web and web[key]['task_sha256']!=digest(job['problem']):
            raise ValueError('Changed task')
        if set(choices[key])!={'pick','reverse'}:
            raise ValueError('Missing choice')
        for decision in choices[key].values():
            if decision['pick'] not in ARMS[:2] or (not decision['valid'] and decision['pick']!='PLAN'):
                raise ValueError('Bad route')
        for arm in ARMS:
            row = records[key,arm]
            if not job['external']:
                screen = row['screen']
                if (screen['answer_sha256']!=row['calls'][-1]['answer_sha256'] and row['status']!='blocked'):
                    raise ValueError('Changed screened answer')
                if len(screen['checks'])!=5 or ('retry' in row and all(s=='pass' for s in screen['checks'])):
                    raise ValueError('Unexpected correction')
            expected = 1 if job['external'] else 64
            for score in [row]+([row['retry']] if 'retry' in row else []):
                if sum(score['checks'].values())!=expected or (score['status']=='pass')!=(score['checks'].get('pass')==expected):
                    raise ValueError('Inconsistent score')
    matched = [t for t in TASKS+GENERAL if t['id'] in web]
    return dict(policy=decisions['policy'],
        coding=table(TASKS,records,choices,web),
        general=table(GENERAL,records,choices,web),
        combined=table(matched,records,choices,web) if matched else None,
        with_feedback=table(TASKS,records,choices,web,True))


if __name__ == '__main__':
    def read(name):
        return json.loads((OUT/(name+'.json')).read_text())
    pilot = read('pilot')
    decisions = read('choices')
    if summarize(pilot)!=pilot['summary'] or decisions['policy']!=pilot['summary']['selected']:
        raise ValueError('Unexpected pilot or selection policy')
    print(json.dumps(replay(read('run'), decisions, read('opus')),indent=2))
