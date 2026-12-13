"""After manual review, import only synthetic code through quality.grade on the Mac."""
import json
from pathlib import Path
import sys

from . import cases, holdout_cases
from .extra import controls
from .holdout import TASKS as SECOND
from .report import collect, summary
from .review import cumulative, requests
from .tasks import TASKS


def verify(work, expected):
    if json.loads((work/'jobs.json').read_text()) != json.loads(json.dumps(expected)):
        raise ValueError('Changed follow-up request')


def reviewed(root, name, out):
    if name == 'first':
        return collect(root/name,TASKS,cases.cases)
    work = root/'fresh'/name
    if name == 'second':
        return collect(work,SECOND,holdout_cases.cases)
    if name == 'budget':
        verify(work,controls())
        return collect(work,SECOND,holdout_cases.cases,follow=True)
    if name == 'review':
        verify(work,requests(root/'first',TASKS,True)+requests(root/'fresh/second',SECOND,False))
        prior = [r for part in ('first','second')
                 for r in json.loads((out/(part+'.json')).read_text())['rows']]
        result = collect(work,TASKS+SECOND,
                         lambda k: (cases if k in cases.BANK else holdout_cases).cases(k),follow=True)
        return cumulative(dict(rows=prior), result)
    raise ValueError('Unknown run')


def split(data):
    for tasks in (TASKS,SECOND):
        keys = {t['id'] for t in tasks}
        rows = [r for r in data['rows'] if r['id'] in keys]
        if rows:
            yield summary(dict(rows=rows))


if __name__ == '__main__':
    root, name, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    data = reviewed(root,name,out)
    totals = list(split(data))
    with (out/(name+'.json')).open('x') as stream:
        print(json.dumps(data,indent=2),file=stream)
    print(json.dumps(totals,indent=2))
