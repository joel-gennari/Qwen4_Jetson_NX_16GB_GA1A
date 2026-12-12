"""Score only by lookup. Do not run this on a modified set of problems."""
import hashlib
import json
import math
from pathlib import Path
from statistics import mean
import sys

from fixtures import CASES
from run import BUDGETS, schedule
from tasks import TASKS, prompt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0,str(ROOT/'chat'))
import thinking

MANUAL = {'py_cursor','cpp_bucket','py_retry','cpp_ring','js_async','py_weight','cpp_window','js_lru'}


def verify():
    for line in (HERE/'frozen.sha256').read_text().splitlines():
        digest, path = line.split('  ',1)
        if hashlib.sha256((ROOT/path).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Frozen input changed: {path}')


def load(folder, phase):
    key = json.loads((HERE/'key.json').read_text())
    rows = {}
    lines = (folder/f'{phase}.jsonl').read_text().splitlines()
    for line,(task,budget) in zip(lines,schedule(phase=='repeat'),strict=True):
        row = json.loads(line)
        digest = hashlib.sha256(prompt(task).encode()).hexdigest()
        if (row['task'],row['budget'],row['phase'],row['sha256']) != (task,budget,phase,digest):
            raise ValueError(f'Unexpected task or order at {task}')
        if row['finish'] not in ('stop','length') or type(row['observed']) is not bool:
            raise ValueError('Invalid response metadata')
        if not math.isfinite(row['wall_s']) or row['wall_s']<=0 or not 0<row['generated']<=3072:
            raise ValueError('Invalid timing or token count')
        patch = row['patch']
        if patch is not None and patch not in key[task]:
            raise ValueError('Unexpected patch encoding')
        valid = patch is not None and row['finish']=='stop'
        if valid and not 0<=row['first_s']<=row['wall_s']:
            raise ValueError('Missing or invalid first token timing')
        row['failed'] = key[task][patch] if valid else None
        rows[task,budget] = row
    return rows


def summarize(rows):
    solved = {r['task'] for r in rows if r['failed']==[]}
    missed = sum(len(r['failed']) for r in rows if r['failed'] is not None)
    unscored = sum(len(CASES[r['task']]) for r in rows if r['failed'] is None)
    first = [r['first_s'] for r in rows if r['failed'] is not None]
    return dict(solved=len(solved), missed=missed, unscored=unscored,
                invalid=sum(r['patch'] is None for r in rows),
                cutoffs=sum(r['finish']=='length' for r in rows),
                mismatches=sum(r['observed']!=bool(r['budget']) for r in rows),
                first_valid_mean_s=round(mean(first),3) if first else None,
                wall_s=round(sum(r['wall_s'] for r in rows),3),
                tokens=sum(r['generated'] for r in rows)),solved


def choices():
    for budget in BUDGETS:
        yield str(budget), {name:budget for name in TASKS}
    yield 'manual', {name:1536 if name in MANUAL else 0 for name in TASKS}
    yield 'auto', {name:thinking.BUDGETS[thinking.select(prompt(name),'auto')] for name in TASKS}


def report(folder):
    verify()
    passes = []
    for phase in ['first','repeat']:
        rows = load(folder,phase)
        passes.append(rows)
        for label,policy in choices():
            summary, solved = summarize([rows[item] for item in policy.items()])
            if label=='1536':
                reference, full = summary, solved
            if label=='auto':
                summary['lost'] = sorted(full-solved)
                summary['saving_pct'] = round(100*(1-summary['wall_s']/reference['wall_s']),2)
                summary['qualified'] = (not summary['lost'] and not summary['mismatches']
                                        and not reference['mismatches']
                                        and summary['wall_s']<=0.8*reference['wall_s'])
            print(json.dumps(dict(phase=phase,mode=label,**summary)))
        for (task,budget),r in rows.items():
            if r['failed']:
                print(json.dumps(dict(phase=phase,task=task,budget=budget,failed_cases=r['failed'])))
    for budget in BUDGETS:
        a,b = passes
        equal = sum(a[name,budget]['failed'] is not None and b[name,budget]['failed'] is not None
                    and a[name,budget]['patch']==b[name,budget]['patch'] for name in TASKS)
        print(json.dumps(dict(budget=budget,same_valid_patch=equal)))


if __name__=='__main__':
    report(Path(sys.argv[1]))
