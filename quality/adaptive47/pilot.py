"""Stage selectors only. Historical solver results stay on the Mac."""
import json
from pathlib import Path
import sys

from quality.decomp45.holdout import TASKS as HARD
from quality.decomp45.prepare import build, digest, inputs
from quality.decomp45.tasks import TASKS as FIRST
from quality.decomp45.workflow import planning
from quality.plan46.collect import checked
from quality.plan46.tasks import TASKS as RECENT
from .route import GUIDANCE, choice, prompt

BANK = FIRST + HARD + RECENT
OUT = Path('results/2026-12-14/lab-47')


def jobs(tasks):
    result = []
    for i, (key, text) in enumerate(inputs(tasks).items()):
        batch = [[policy, prompt(text, policy), 256] for policy in GUIDANCE]
        result.append(dict(id=key, requests=batch[::(-1 if i%2 else 1)]))
    return result


def routes(work, tasks):
    health, items = checked(work, jobs(tasks))
    rows = []
    for (key, arm), item in items.items():
        pick, valid = choice(item['answer'], item['finish'])
        rows.append(dict(id=key, policy=arm, pick=pick, valid=valid, call=item['calls'][0]))
    return dict(guard=health, rows=rows)


def outcomes():
    result = {}
    paths = [OUT.parent/'lab-45'/(p+'.json') for p in ('first','second','budget','review')]
    problems = inputs(BANK)
    for path in paths+[OUT.parent/'lab-46/run.json']:
        for r in json.loads(path.read_text())['rows']:
            if r['arm'] not in ('F','C'):
                continue
            key = r['id']
            text = problems[key]
            name = 'DIRECT' if r['arm']=='F' else 'PLAN'
            if r['calls'][0]['prompt_sha256'] != digest(text if name=='DIRECT' else planning(text)):
                raise ValueError('Changed historical problem')
            if name in result.setdefault(key, {}):
                raise ValueError('Duplicate historical result')
            result[key][name] = r['status']=='pass'
    if set(result)!=set(problems) or any(len(v)!=2 for v in result.values()):
        raise ValueError('Incomplete history')
    return result


def summarize(data):
    bank = outcomes()
    totals = {a:sum(v[a] for v in bank.values()) for a in ('DIRECT','PLAN')}
    totals['ceiling'] = sum(any(v.values()) for v in bank.values())
    for policy in GUIDANCE:
        rows = [r for r in data['rows'] if r['policy']==policy]
        if len(rows)!=len(bank) or {r['id'] for r in rows}!=set(bank):
            raise ValueError('Incomplete selectors')
        totals[policy] = dict(solved=sum(bank[r['id']][r['pick']] for r in rows),
            direct=sum(r['pick']=='DIRECT' for r in rows), invalid=sum(not r['valid'] for r in rows))
    totals['selected'] = max(GUIDANCE, key=lambda p:(totals[p]['solved'],-totals[p]['invalid']))
    return totals


if __name__ == '__main__':
    root = Path(sys.argv[1])
    if not root.exists():
        build(root,jobs(BANK))
    else:
        data = routes(root,BANK)
        data['summary'] = summarize(data)
        with (OUT/'pilot.json').open('x') as f:
            print(json.dumps(data,indent=2),file=f)
        print(data['summary'])
