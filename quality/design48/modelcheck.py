"""Use the same frozen menu pair on unseen prompts. No labels in the model request."""
from collections import Counter
import json
from pathlib import Path
import sys

from chat.specialists import select
from . import selector
from .collect import guard
from .bench import digest

CODES = {'frontend':'F','design-critique':'C','ux-writing':'W'}
DATA = [s.split(' ',1) for s in (selector.BANK/'modelcheck.txt').read_text().splitlines()]


def jobs():
    items = []
    menus = selector.jobs()[0]['requests']
    for i,(_,question) in enumerate(DATA):
        pair=[[a,t.rpartition('Request: ')[0]+'Request: '+question,b] for a,t,b in menus]
        items.append(dict(id=i+1,requests=pair[::-1] if i%2 else pair))
    return items


def prepare(root):
    selector.prepare(root)
    (root/'jobs.json').write_text(json.dumps(jobs(), indent=2))
    selector.manifest(root)


def report(root):
    limits=guard(root)
    rows,answers=[[json.loads(line) for line in (root/name).read_text().splitlines()]
                  for name in ('rows.jsonl','answers.private')]
    expected=[(j['id'],a,digest(t)) for j in jobs() for a,t,_ in j['requests']]
    if not len(rows)==len(answers)==len(expected):
        raise ValueError('Incomplete classifier run')
    actual=''.join(label.replace('X','G') for label,_ in DATA)
    local=''.join(CODES.get((select(task) or {}).get('key'),'G') for _,task in DATA)
    choices={'local':local,'normal':'','reverse':''}
    for row,answer,item in zip(rows,answers,expected):
        if ((row['id'],row['arm'],row['prompt_sha256'])!=item or row['answer_sha256']!=digest(answer)
                or row['cache_n'] or row['thought'] or row['route']!='coding'):
            raise ValueError('Unexpected telemetry')
        valid=row['finish']=='stop' and answer.strip() in selector.OPTIONS
        choices[row['arm']]+=answer.strip() if valid else '?'
    pair=list(zip(choices['normal'],choices['reverse']))
    both=''.join(a if a==b and a!='?' else 'G' for a,b in pair)
    choices['fallback']=''.join(a if l=='G' else l for a,l in zip(both,local))
    choices['agree']=both
    result={}
    for arm,pred in choices.items():
        result[arm]=dict(predictions=pred,correct=sum(a==b for a,b in zip(actual,pred)),
                         correct_by_class=Counter(a for a,b in zip(actual,pred) if a==b),
                         unnecessary=sum(a=='G' and b in 'CFW' for a,b in zip(actual,pred)),
                         invalid=pred.count('?'))
    return dict(guard=limits,results=result,flips=sum(a!=b for a,b in pair),rows=rows)


if __name__ == '__main__':
    root=Path(sys.argv[2])
    if sys.argv[1]=='prepare':
        prepare(root)
    else:
        print(json.dumps(report(root),indent=2))
