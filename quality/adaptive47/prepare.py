"""Separate decision and solver bundles. No examples or grades in either."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

from quality.decomp45.prepare import build, inputs
from .pilot import OUT, summarize
from .route import prompt
from .tasks import TASKS
from .general import GENERAL


def policy():
    data = json.loads((OUT/'pilot.json').read_text())
    if data['summary'] != summarize(data):
        raise ValueError('Pilot mismatch')
    return data['summary']['selected']


def decisions(selected):
    jobs = []
    for i, job in enumerate(problems()):
        key, text = job['id'], job['problem']
        pair = [[label, prompt(text, selected, flip), 256]
                for label, flip in [('pick', False), ('reverse', True)]]
        if job['external']=='integer':
            for request in pair:
                request[1] = request[1].replace('produce the function.', 'produce the integer.').replace(
                    'to implement from', 'to solve from').replace('Do not implement it yet.', 'Do not solve it yet.')
        jobs.append(dict(id=key, requests=pair[::-1] if i%2 else pair))
    return jobs


def problems():
    return ([dict(id=k, problem=v, external='') for k,v in inputs(TASKS).items()]
            + [dict(id=t['id'], problem=t['prompt'], external='integer') for t in GENERAL])


def stage(work, jobs):
    build(work, jobs)
    # Pin the speculative path even for ordinary arithmetic containing "add".
    client = work/'short.py'
    source = client.read_text()
    marker = "return dict(model='qwen4',"
    if source.count(marker)!=1:
        raise ValueError('Unexpected payload builder')
    client.write_text(source.replace(marker, marker+" qwen4_mode='coding',"))
    manifest(work)


def solvers(work):
    stage(work, problems())
    # Recreate the package import path needed by the unchanged choice/solve module.
    pkg = work/'quality/decomp45'
    pkg.mkdir(parents=True)
    (work/'workflow.py').rename(pkg/'workflow.py')
    shutil.copyfile(Path(__file__).with_name('strategies.py'), work/'workflow.py')
    shutil.copyfile(Path(__file__).with_name('route.py'), work/'route.py')
    manifest(work)


def manifest(work):
    files = [p for p in sorted(work.rglob('*')) if p.is_file() and p.name!='inputs.sha256']
    (work/'inputs.sha256').write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(work)}\n' for p in files))


if __name__ == '__main__':
    root = Path(sys.argv[1])
    stage(root/'pick', decisions(policy()))
    solvers(root/'solve')
