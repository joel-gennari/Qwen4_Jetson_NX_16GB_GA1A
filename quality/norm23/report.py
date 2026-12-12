"""Verify the native schedule and replay grades without executing stored answers."""
from collections import Counter
import argparse
import json
from pathlib import Path
from quality.norm23 import trial, cases
from quality.probe22.report import grade, read, telemetry


def collect(folder,stage):
    tasks = cases.DEV if stage=='dev' else cases.TEST
    load,*rows = read(folder/'code.jsonl')
    answers = read(folder/'code.private')
    if len(rows)!=len(answers) or load['stage']!=stage:
        raise ValueError('Wrong run')
    return dict(**load,**telemetry(folder,'code'),
                code=[grade(tasks[r['index']],r,a) for r,a in zip(rows,answers)])


def summary(data):
    stage = data['stage']
    jobs = trial.prompts(stage)['code']
    tasks = cases.DEV if stage=='dev' else cases.TEST
    modes = trial.MODES if stage=='dev' else trial.MODES[:3]
    if [(r['index'],r['mode']) for r in data['code']]!=list(trial.schedule(len(tasks),modes)):
        raise ValueError('Wrong rotation')
    result = {}
    for mode in modes:
        rows = [r for r in data['code'] if r['mode']==mode]
        for task,job,r in zip(tasks,jobs,rows):
            if (r['name']!=task[0] or r['prompt_sha256']!=trial.digest(job)
                    or not 0<r['tokens']<=80 or r['wall_s']<=0 or r['grade_s']<0
                    or r['cutoff']!=(r['status']=='cutoff')
                    or (r['status']=='pass')!=(r['checks']==['pass']*12)):
                raise ValueError('Bad grade')
        wins = {r['name'] for r in rows if r['status']=='pass'}
        if mode=='8':
            base = wins
        elapsed = sum(r['wall_s']+r['grade_s'] for r in rows)
        result[mode] = dict(solved=len(wins),gained=sorted(wins-base),lost=sorted(base-wins),
                            status=dict(Counter(r['status'] for r in rows)),
                            checked=sum(r['checks'].count('pass') for r in rows),
                            tokens=sum(r['tokens'] for r in rows),total_s=round(elapsed,3),
                            solves_hour=round(3600*len(wins)/elapsed,2))
    return result


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('records',type=Path)
    p.add_argument('--reviewed',type=Path)
    p.add_argument('--stage',choices=['dev','test'])
    args = p.parse_args()
    if args.reviewed:
        if not args.stage:
            p.error('Choose the frozen task bank')
        data = collect(args.reviewed,args.stage)
        summary(data)
        with args.records.open('x') as out:
            print(json.dumps(data,indent=2),file=out)
    print(json.dumps(summary(json.loads(args.records.read_text())),indent=2))
