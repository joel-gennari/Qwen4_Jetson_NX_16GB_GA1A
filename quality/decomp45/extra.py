"""Prepare the second blind batch and two counterbalanced reasoning controls."""
import json
from pathlib import Path
import sys

from .holdout import TASKS
from .prepare import build, inputs
from .workflow import planning, usable

STATE = """Before coding, identify what must be tracked and which rules constrain it. Work out the order of updates, what should stay unchanged, and a small edge case that distinguishes a plausible misinterpretation. Check the intended result against the caller. Keep the analysis private. Output only the function."""


def controls():
    jobs = []
    for i, (key, text) in enumerate(inputs(TASKS).items()):
        requests = [('F', text, 1024), ('G', text+'\n\n'+STATE, 1024)]
        if i % 4 in (1, 2):
            requests.reverse()
        jobs.append(dict(id=key, requests=requests))
    return jobs


def prepare(work):
    tasks = inputs(TASKS)
    if not work.exists():
        work.mkdir(mode=0o700)
        for arm, task in [('D', planning), ('E', str)]:
            (work/f'{arm}.json').write_text(json.dumps({k:task(v) for k,v in tasks.items()},indent=2))
        return
    plans = json.loads((work/'plans.private').read_text())
    if plans.keys() != tasks.keys() or not all(usable(p,'stop') for p in plans.values()):
        raise ValueError('Missing or invalid plan')
    build(work/'second', [dict(id=k, problem=v, external=plans[k]) for k,v in tasks.items()])
    build(work/'budget', controls())


if __name__ == '__main__':
    prepare(Path(sys.argv[1]))
