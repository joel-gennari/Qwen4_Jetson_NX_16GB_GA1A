"""Reconcile the public run receipts, cold prompt hashes and offline project scores."""
from collections import Counter
import json
from pathlib import Path
import re

from ga1a_os.ista_session import REPAIR_SHA
from jetson.ista133.report import records
from jetson.ista135 import bundle
from quality.ista110.report import require
from quality.ista135 import counts, tasks

ROOT = Path(__file__).resolve().parents[2]/'results/2026-12-18/lab-135'
R6 = '5bb8459060bf01f75af59307065f7970edddf2d293cbe80c03d20ed30ccee110'


def measured(folder, label='paired', *, evidence=ROOT):
    reference = label in ('iq1','matched')
    require(reference or label in ('paired','joint','confirm'), 'Unknown profile')
    pin, start, *calls, end = records(folder,label)
    require(pin == {'router':R6 if reference else REPAIR_SHA}, 'Wrong router')
    require(start['label'] == end['label'] == label and start['batch'] == (1024 if reference else 512)
            and end['routes'] == end['coding'] == len(calls)+1 and end['samples'] >= start['samples'] > 0
            and end['min_mib'] >= 1300 and end['max_c'] < 75, 'Dispatch or guard mismatch')
    if reference:
        require(end['cuda_mib'] == [9576.77,400.71], 'Wrong IQ1_M placement')
    else:
        require(start['checkpoints'] == 2 and end['saves'] == end['restores'] == 0
                and end['four_rows'] and end['graph_hits'] > 0
                and end['cuda_mib'] == [10359.55,400.71], 'Wrong 32K placement')
    renderer = {'iq1':bundle.reference,'paired':bundle.requests,'joint':bundle.joint_requests}
    if label in ('confirm','matched'):
        jobs = bundle.confirmation(development(evidence)['selected'])
    else:
        jobs = renderer[label](tasks())
    for i,(row,job) in enumerate(zip(calls,jobs,strict=True)):
        del job['prompt']
        require(row['index'] == i and all(row[k] == v for k,v in job.items()),
                'Wrong prompt, attempt, target or sampler')
        require(0 < row['tokens'] <= 2048 and row['cached'] == 0 and 0 < row['generated'] <= 1024
                and row['finish'] in ('stop','length') and re.fullmatch('[0-9a-f]{64}',row['sha256'])
                and 0 < row['prompt_ms'] < row['seconds']*1000
                and 0 < row['gen_ms'] < row['seconds']*1000 and 0 <= row['accepted'] <= row['proposed'],
                'Invalid timing or answer')
    return calls,end


def validate(pair, grade, totals):
    joint = grade['arm'] in bundle.JOINT
    require([r['target'] for r in pair] == (['both'] if joint else list(bundle.TARGETS))
            and all(grade['name'] == r['name'] and grade['arm'] == r['arm'] for r in pair)
            and grade['answers'] == [r['sha256'] for r in pair] and grade['verify_ms'] >= 0,
            'Different proposals or check order')
    for row,status in zip(pair*2 if joint else pair,grade['edits'],strict=True):
        require(status in ('cutoff','format','applicable','unchanged','wrong_file','redundant_read','search')
                and (status == 'cutoff') == (row['finish'] == 'length'), 'Incorrect delivery')
    if joint and 'redundant_read' in grade['edits']:
        require(grade['edits'] == ['redundant_read']*2, 'Inconsistent joint read')
    result = grade['result']
    if grade['edits'] != ['applicable']*2:
        require(result is None, 'Partial edit scored')
        return False
    require(result is not None and grade['verify_ms'] > 0, 'Missing verification')
    for part,count in totals.items():
        check = result[part]
        require(check['total'] == count and 0 <= check['passed'] <= count
                and (check['status']=='pass') == (check['passed']==count),'Incorrect counts')
    solved = all(result[p]['status']=='pass' for p in totals)
    require(result['solved'] is solved, 'Wrong solve status')
    return solved


def metrics(rows, grades, totals):
    joint = rows[0]['arm'] in bundle.JOINT
    width = 1 if joint else 2
    passed = []
    for i,grade in enumerate(grades):
        if validate(rows[width*i:width*(i+1)],grade,totals[grade['name']]):
            passed.append(grade['name'])
    require(len(grades) == len(totals) and len(rows) == len(grades)*width, 'Missing projects')
    seconds = sum(r['seconds'] for r in rows)
    verify = sum(g['verify_ms'] for g in grades)/1000
    generated = sum(r['generated'] for r in rows)
    return dict(requests=len(rows), solves=len(passed), passed=passed,
                delivery=dict(Counter(s for g in grades for s in g['edits'])),
                redundant_requests=sum(g['edits'].count('redundant_read') for g in grades)
                                   // (2 if joint else 1),
                checks_passed=sum(g['result'][part]['passed'] for g in grades if g['result']
                                  for part in totals[g['name']]),
                checks_available=sum(sum(parts.values()) for parts in totals.values()),
                applied_pairs=sum(g['result'] is not None for g in grades),
                cutoffs=sum(r['finish']=='length' for r in rows),
                seconds=round(seconds,3), verify_seconds=round(verify,3),
                fixes_per_hour=round(len(passed)*3600/(seconds+verify),2),
                generated=generated, generation_tps=round(1000*generated/sum(r['gen_ms'] for r in rows),2),
                request_tps=round(generated/seconds,2))


def development(root=ROOT):
    totals = counts()
    sizes, stats, runs = {}, {}, {}
    for label,arms in [('paired',list(bundle.PENALTY)), ('iq1',['iq1']), ('joint',bundle.JOINT)]:
        rows,end = measured(root,label)
        stats[label] = {k:end[k] for k in ('min_mib','max_c','samples')}
        grades = json.loads((root/(label+'-grades.json')).read_text())
        stride = 1 if label == 'joint' else 2
        require([r['arm'] for r in rows[::stride]] == [g['arm'] for g in grades],
                'Wrong grade order')
        for row in rows:
            key = row['prompt_sha256']
            require(row['tokens']==sizes.setdefault(key,row['tokens']), 'Different tokenization')
        for arm in arms:
            runs[arm] = metrics([r for r in rows if r['arm']==arm],
                                [g for g in grades if g['arm']==arm],totals)
    a,b = runs['current'], runs['repair']
    lost = [n for n in a['passed'] if n not in b['passed']]
    gained = [n for n in b['passed'] if n not in a['passed']]
    advance = (b['solves']>=5 and bool(gained) and not lost and b['cutoffs']<=a['cutoffs']
               and b['seconds'] <= 1.05*a['seconds'])
    joint_ok = {}
    for key in bundle.JOINT:
        joint = runs[key]
        retained = set(a['passed']+b['passed']).issubset(joint['passed'])
        joint_ok[key] = (joint['solves']>=5 and retained
                         and joint['seconds'] <= 0.8*min(a['seconds'],b['seconds']))
    eligible = [k for k in bundle.JOINT if joint_ok[k]]
    selected = min(eligible,key=lambda k:(-runs[k]['solves'],runs[k]['seconds']),default=None)
    return dict(runs=runs, guard=stats, gained=gained, lost=lost, selected=selected,
                advance=advance, joint_advance=joint_ok)


def report(root=ROOT):
    summary = development(root)
    if summary['selected'] is not None:
        confirmation = dict(arm=summary['selected'])
        inputs = []
        for label, package in [('confirm','ista'),('matched','iq1')]:
            calls,end = measured(root,label,evidence=root)
            grades = json.loads((root/(label+'-grades.json')).read_text())
            inputs.append([(r['prompt_sha256'],r['tokens'],r['penalty']) for r in calls])
            confirmation[package] = metrics(calls,grades,counts(held=True))
            summary['guard'][label] = {k:end[k] for k in ('min_mib','max_c','samples')}
        require(inputs[0]==inputs[1], 'Different confirmation prompts')
        confirmation['confirmed'] = confirmation['ista']['solves']==4
        summary['confirmation'] = confirmation
    return summary


if __name__ == '__main__':
    print(json.dumps(report(),indent=2))
