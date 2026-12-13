"""Save or replay first answers without requiring a completed retry run."""
import argparse
import json
from pathlib import Path

from .collect import assess, checked, generate, problems, TASKS, GENERAL, ARMS
from .report import OUT, unique, table
from .order import diagnostic


def first(root):
    guard, items = checked(root/'solve',problems(),generate)
    rows = []
    for task in TASKS+GENERAL:
        key = task['id']
        for arm in ARMS:
            item = items[key,arm]
            rows.append(dict(id=key,arm=arm,group=task['group'],calls=item['calls'],**assess(task,item)))
    return dict(guard=guard,rows=rows)


def replay(data, decisions, opus):
    records = unique(data['rows'],lambda r:(r['id'],r['arm']))
    web = unique(opus['rows'],lambda r:r['id'])
    choices = decisions['rows']
    return {name:dict(table(tasks,records,choices,web),
                      consensus=diagnostic(choices,records,tasks,False))
            for name,tasks in [('coding',TASKS),('general',GENERAL),('combined',TASKS+GENERAL)]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed',type=Path)
    args = parser.parse_args()
    if args.reviewed:
        result = first(args.reviewed)
    else:
        result = replay(*(json.loads((OUT/(k+'.json')).read_text()) for k in ('first','choices','opus')))
    print(json.dumps(result,indent=2))
