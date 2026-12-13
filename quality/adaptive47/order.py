"""Predeclared sensitivity diagnostic. Never consult grades to choose a route."""
import json

from .pilot import OUT
from .report import attempt, tally, unique
from .tasks import TASKS
from .general import GENERAL


def consensus(options):
    a, b = options['pick'], options['reverse']
    if a['valid'] and b['valid'] and a['pick']==b['pick']:
        return a['pick']
    return 'CUSTOM'


def diagnostic(choices, records, tasks, retry):
    rows, flips = [], []
    for task in tasks:
        key = task['id']
        pair = choices[key]
        arm = consensus(pair)
        if arm=='CUSTOM':
            flips.append(key)
        row = attempt(records,choices,key,arm,retry)
        row['calls'] = [pair[k]['call'] for k in ('pick','reverse')] + row['calls']
        rows.append(row)
    failures = [task['id'] for task,row in zip(tasks,rows,strict=True) if row['status']!='pass']
    result = dict(custom=flips,solved=len(tasks)-len(failures),total=len(tasks),failures=failures)
    tally(result,rows)
    return result


def analyze(run, decisions):
    records = unique(run['rows'], lambda r:(r['id'],r['arm']))
    return {label:diagnostic(decisions['rows'],records,tasks,retry)
            for label,tasks,retry in [('coding',TASKS,False),('general',GENERAL,False),
                                      ('with_feedback',TASKS,True)]}


if __name__ == '__main__':
    print(json.dumps(analyze(json.loads((OUT/'run.json').read_text()),
                             json.loads((OUT/'choices.json').read_text())),indent=2))
