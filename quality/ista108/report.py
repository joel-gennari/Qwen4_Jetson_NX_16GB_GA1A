"""Reconcile strict single-answer scores on the Mac, including all misses."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from ista.check import LAB
from jetson.ista99.report import guard
from quality.ista108.tasks import CONDITIONS, schedule
from quality.ista108.keys import keys


def check_job(job, row):
    spec = dict(job)
    spec['prompt_sha256'] = sha256(spec.pop('prompt').encode()).hexdigest()
    if any(row[k] != v for k,v in spec.items()):
        raise ValueError('Unexpected prompt or condition')
    pattern = r'[A-D]' if job['kind']=='patch' else r'0|[1-9][0-9]{0,8}'
    if (row['finish'] not in ('stop','length') or not 0 < row['input'] <= 2048-row['limit']
            or not 0 < row['generated'] <= row['limit'] or row['cache'] or row['route']!='coding'
            or not 0 < row['seconds'] < 120 or type(row['thought']) is not bool
            or row['value'] is not None and not re.fullmatch(pattern,row['value'])):
        raise ValueError('Unexpected completion')


def score(rows, key):
    passed, wrong, invalid, cutoffs, signal = [], [], [], [], []
    for r in rows:
        name = r['name']
        if r['thought'] != bool(r['budget']):
            signal.append(name)
        if r['finish'] != 'stop':
            cutoffs.append(name)
        elif r['value'] is None:
            invalid.append(name)
        elif r['value'] == key[name]:
            passed.append(name)
        else:
            wrong.append(name)
    return dict(solved=len(passed), passed=passed, incorrect=wrong, format_errors=invalid,
                cutoffs=cutoffs, signal_mismatches=signal, generated=sum(r['generated'] for r in rows),
                seconds=round(sum(r['seconds'] for r in rows),3),
                by_kind={k:sum(r['name'] in passed and r['kind']==k for r in rows)
                         for k in ('patch','math','logic')})


def arm(root,i,reference):
    if (root/f'{i}.exit').read_text().strip()!='0':
        raise ValueError('Failed arm')
    cfg = json.loads((root/f'{i}.json').read_text())
    start = cfg.pop('startup_s')
    if not 0 < start <= 181 or cfg != reference:
        raise ValueError('Library, dispatch or configuration mismatch')
    rows = list(map(json.loads,(root/f'{i}.jsonl').read_text().splitlines()))
    for r,budget in zip(rows[:2],(0,512),strict=True):
        if (r['kind']!='smoke' or r['budget']!=budget or r['value']!='7'
                or r['finish']!='stop' or r['thought']!=bool(budget)):
            raise ValueError('Smoke failure')
    for job,row in zip(schedule(),rows[2:],strict=True):
        check_job(job,row)
    result = {arm:score([r for r in rows if r['arm']==arm],keys()) for arm in CONDITIONS}
    for a,b in zip(CONDITIONS,CONDITIONS[1:]):
        before,after = (set(result[k]['passed']) for k in (a,b))
        result[b]['gained'] = sorted(after-before)
        result[b]['lost'] = sorted(before-after)
    return dict(startup_s=start,guard=guard(root/f'{i}.csv'),conditions=result)


def report(root):
    from quality.ista108.bundle import PARENT, RECEIPT, SCHEDULE
    if (root/'exit').read_text().strip()!='0':
        raise ValueError('Incomplete restoration')
    gaia = json.loads((LAB/'pairs/0.json').read_text())
    gaia.update(gates=[],extra=[])
    evidence = LAB.parent/f'lab-{PARENT[4:]}'/PARENT/'pairs'
    if (sha256((evidence/'qualification.txt').read_bytes()).hexdigest() != RECEIPT
            or not json.loads((evidence/'summary.json').read_text())['retain_isolated']
            or sha256(json.dumps(schedule()).encode()).hexdigest() != SCHEDULE):
        raise ValueError('Model or question set drift')
    ista = json.loads((evidence/'1.json').read_text())
    del ista['startup_s']
    ista['mode'] = 'tuned'
    return dict(verify=guard(root/'verify.csv'), gaia=arm(root,0,gaia), ista=arm(root,1,ista))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1])),indent=2))
