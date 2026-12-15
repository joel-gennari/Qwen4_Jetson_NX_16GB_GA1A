"""Freeze the exact six reference prompts and hashes in a temporary bundle."""
from pathlib import Path
import hashlib
import json
import shutil
import sys

REFERENCE = Path('results/2026-12-12/lab-16/confirmation/compare')
HERE = Path(__file__).resolve().parent


def cases():
    from jetson.round16.trial16 import requests, ORDER
    rows = []
    for index, (arm, names) in enumerate(ORDER):
        if arm != 'B':
            continue
        recorded = dict((r['case'], r) for r in map(json.loads, (REFERENCE/f'{index}.jsonl').read_text().splitlines()))
        for task, _ in requests(index, False):
            name = task[0]
            if name not in names:
                continue
            row = recorded[name]
            timing = row['timings']
            rows.append(dict(task=task, sha256=row['sha256'], finish=row['finish'],
                             **{k: timing[k] for k in ('prompt_n','predicted_n','draft_n','draft_n_accepted')}))
    if [r['task'][0] for r in rows] != ['stock','calendar','tiles','runsort','sphere','quota']:
        raise ValueError('Unexpected reference task order')
    return rows


def build(target):
    tasks = cases()
    target.mkdir(mode=0o700)
    (target/'tasks.json').write_text(json.dumps(tasks))
    for src, dest in [('quality/decomp45/run','run'), ('quality/review27/client.py','transport.py'),
                      ('jetson/boost.sha256','boost.sha256'), ('jetson/tune/monitor.py','monitor.py'),
                      ('jetson/bench.py','bench.py'), (HERE/'client.py','client.py')]:
        shutil.copyfile(src, target/dest)
    (target/'inputs.sha256').write_text(''.join(
        f'{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in sorted(target.iterdir())))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
