"""Build unconditional review requests. No access to tests, grades or Codex submissions."""
from pathlib import Path
import sys

from chat.answer_check import prompt
from .prepare import build, inputs
from .report import read_private
from .tasks import TASKS
from .holdout import TASKS as SECOND


def requests(work, tasks, compare):
    answers = {row['id']:answer for row,answer in read_private(work)
               if row['arm']=='C' and row['stage']=='answer' and row['finish']=='stop'}
    problems = inputs(tasks)
    if answers.keys() != problems.keys():
        raise ValueError('Incomplete self-planned answers. Account for blocked tasks before proceeding.')
    jobs = []
    for i, (key, text) in enumerate(problems.items()):
        calls = [('H', prompt(text, answers[key]), 1024)]
        if compare:
            calls.insert(0, ('F',text,1024))
            if i % 4 in (1,2):
                calls.reverse()
        jobs.append(dict(id=key, requests=calls))
    return jobs


def cumulative(prior, reviewed):
    """Preserve the C outcome separately, carry both calls into H costs."""
    by_id = {r['id']:r for r in prior['rows'] if r['arm']=='C'}
    rows = []
    for row in reviewed['rows']:
        if row['arm']=='H':
            original = by_id.pop(row['id'])
            if len(row['calls']) != 1 or len(original['calls']) != 2:
                raise ValueError('Missing or duplicated workflow calls')
            row = dict(row, calls=original['calls'] + row['calls'])
        rows.append(row)
    if by_id:
        raise ValueError('Missing review')
    return dict(guard=reviewed['guard'], rows=rows)


if __name__ == '__main__':
    root = Path(sys.argv[1])
    jobs = requests(root/'first',TASKS,True) + requests(root/'fresh/second',SECOND,False)
    build(root/'fresh/review',jobs)
