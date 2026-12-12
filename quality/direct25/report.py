"""Replay fixed comparisons without private answers or access to a model."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

from quality.direct25.cases import fresh
from quality.direct25.client import digest
from quality.direct25.prepare import OLD, read

ROOT = Path('results/2026-12-13/lab-25')


def previous():
    baseline = read(OLD/'search/next.jsonl')[-2:]
    lab = json.loads((OLD/'direct.json').read_text())['calls'][-2:]
    return {row['name']: (row,other) for row,other in zip(baseline,lab,strict=True)}


def sequence(stage):
    if stage == 'fresh':
        jobs = [(name,digest(data['messages'][0]['content']),data.get('reasoning_budget_tokens',0))
                for name,data in fresh()]
    else:
        jobs = [(name,row['prompt_sha256'],512) for name,(row,_) in previous().items()]
    if stage == 'small':
        jobs = jobs[-1:]
    for i,job in enumerate(jobs):
        order = (True,) if stage in ('plain','small') else ((True,False) if i%2 else (False,True))
        for direct in order:
            yield (*job,direct)


def verify(data, stage):
    rows = data['rows']
    if not (0<data['max_C']<75 and data['min_MiB']>=1200 and 0<data['load_s']<=120 and
            data['samples'] >= sum(r['wall_s'] for r in rows)):
        raise ValueError('Guard or load')
    refs = previous()
    lengths = {}
    expected = list(sequence(stage))
    if [(r['name'],r['prompt_sha256'],r['budget'],r['direct']) for r in rows] != expected:
        raise ValueError('Changed request or order')
    for r in rows:
        name = r['name']
        size = r['prompt_tokens']
        if (r['route']!='edits' or r['cached'] or r['observed']!=bool(r['budget']) or
                not 0<r['tokens']<=(1536 if r['budget'] else 128) or
                not 0<r['generation_ms']<=r['wall_s']*1000 or not 0<r['wall_s']<=240 or
                r['finish'] not in ('stop','length') or not 0<=r['accepted']<=r['proposed'] or
                size<=0 or lengths.setdefault((name,r['budget']),size)!=size):
            raise ValueError('Request controls')
        if r['direct']:
            if any(r[k] for k in ('rounds','peak','proposed','accepted')):
                raise ValueError('Unexpected draft work')
        elif not all(r[k]>0 for k in ('rounds','peak','proposed')):
            raise ValueError('Missing positive control')
        if stage!='fresh' and size!=refs[name][0]['prompt_tokens']:
            raise ValueError('Changed historical prompt size')
        if stage in ('plain','small') and (r['dflash'] or r['ubatch']!=(1024 if stage=='plain' else 128)):
            raise ValueError('Control settings')
        empty = r['status'] in ('cutoff','format')
        if ((r['finish']=='length')!=(r['status']=='cutoff') or
                len(r['checks'])!=(0 if empty else 82 if stage=='fresh' else 110) or
                (r['status']=='pass')!=(set(r['checks'])=={'pass'}) or r['grade_s']<=0):
            raise ValueError('Grade or coverage')


def totals(rows):
    solved = [r['name'] for r in rows if r['status']=='pass']
    request = sum(r['wall_s'] for r in rows)
    elapsed = request + sum(r['grade_s'] for r in rows)
    generated = sum(r['tokens'] for r in rows)
    seconds = sum(r['generation_ms'] for r in rows)/1000
    return dict(requests=len(rows),solves=len(solved),status=dict(Counter(r['status'] for r in rows)),
                missed=[r['name'] for r in rows if r['name'] not in solved],
                tokens=generated,generation_s=round(seconds,5),tokens_s=round(generated/seconds,2),
                proposed=sum(r['proposed'] for r in rows),accepted=sum(r['accepted'] for r in rows),
                request_s=round(request,4),request_grade_s=round(elapsed,4),
                median_request_s=round(median(r['wall_s'] for r in rows),4),
                solves_hour=round(3600*len(solved)/elapsed,2))


def paired(rows):
    arms = [[r for r in rows if r['direct']==direct] for direct in (False,True)]
    base, direct = [{r['name'] for r in arm if r['status']=='pass'} for arm in arms]
    pairs = list(zip(*arms,strict=True))
    changed = [a['name'] for a,b in pairs if a['answer_sha256']!=b['answer_sha256']]
    return dict(default=totals(arms[0]),direct=totals(arms[1]),gained=sorted(direct-base),
                lost=sorted(base-direct),changed_answers=changed,
                direct_faster=sum(b['wall_s']<a['wall_s'] for a,b in pairs))


def summary(root):
    result = {}
    refs = previous()
    resident = {}
    for stage in ('history','fresh','plain','small'):
        path = root/(stage+'.json')
        if stage=='small' and not path.exists():
            continue
        data = json.loads(path.read_text())
        verify(data,stage)
        rows = data['rows']
        report = {key:value for key,value in data.items() if key!='rows'}
        if stage=='fresh':
            for budget, key in ((0,'off'),(512,'short')):
                subset = [r for r in rows if r['budget']==budget]
                scores = paired(subset)
                for direct, arm in enumerate(('default','direct')):
                    scores[arm]['false_passes'] = [r['name'] for r in subset if r['direct']==bool(direct)
                                                  and r['checks'][:2]==['pass']*2 and r['status']!='pass']
                report[key] = scores
        else:
            if stage=='history':
                report.update(paired(rows))
                resident = {r['name']:r['answer_sha256'] for r in rows if r['direct']}
            report['calls'] = []
            for r in rows:
                boost, lab = refs[r['name']]
                checks = r['checks']
                report['calls'].append(dict(name=r['name'],direct=r['direct'],status=r['status'],
                                            function_pass=checks[:29].count('pass'),
                                            partner_pass=checks[29:83].count('pass'),
                                            caller_pass=checks[83:].count('pass'),
                                            same_boost=r['answer_sha256']==boost['answer_sha256'],
                                            same_lab=r['answer_sha256']==lab['answer_sha256'],
                                            wall_s=r['wall_s']))
                if stage!='history':
                    report['calls'][-1]['same_resident'] = r['answer_sha256']==resident[r['name']]
        result[stage] = report
    return result


if __name__ == '__main__':
    print(json.dumps(summary(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT),indent=2))
