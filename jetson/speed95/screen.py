"""Stop before a full qualification if earlier caller failures still reproduce."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

from jetson.speed71.report import ORDER, EDITS, rate
from jetson.speed84 import bundle
from jetson.speed94.check import CANDIDATE, CALLERS, LIMIT

LONG = ('stock', 'runsort', 'quota')
FRESH = (
    ('badges.py calls count(users) and needs 2 for ["jo", "mo", "jo"] and 0 for []. '
     'A returns len(users). B returns len(set(users)).', 'B'),
    ('screen.py uses visible(rows) and must keep the original order and preserve duplicate rows. '
     'A returns list(rows). B returns sorted(set(rows)).', 'A'),
    ('reports.py asks bucket(59) for 0, bucket(60) for 1 and bucket(125) for 2. '
     'A returns seconds % 60. B returns seconds // 60.', 'B'),
)


def groups():
    original = {j['task'][0]: j for group in bundle.groups() for j in group}
    jobs = []
    for i, (task, expected) in enumerate(CALLERS):
        question = 'Review this Python edit. ' + task + ' Which change preserves the specified behaviour? Reply only A or B.'
        replay = dict(task=[f'repeat{i}', question, LIMIT, expected], expected={})
        jobs.append([original[LONG[i]], original[EDITS[i]], replay])
    return jobs


def build(folder, gpu):
    bundle.build(folder, gpu, CANDIDATE, callers=FRESH, caller_limit=LIMIT)
    path = folder/'tasks.json'
    spec = json.loads(path.read_text())
    spec['jobs'] = groups()
    path.write_text(json.dumps(spec))
    inputs = folder/'inputs.sha256'
    inputs.write_text(''.join(f'{sha256(f.read_bytes()).hexdigest()}  {f.name}\n'
                              for f in sorted(folder.iterdir()) if f != inputs))


def evaluate(folder):
    arms = {'A': {}, 'B': {}}
    rows = groups()
    result = {}
    if (folder/'exit').read_text().strip() != '0':
        raise ValueError('Unfinished run')
    for i, arm in enumerate(ORDER):
        group = i//2
        if (folder/f'{i}.exit').read_text().strip() != '0':
            raise ValueError('Arm failed')
        timing = list(map(json.loads, (folder/f'{i}.jsonl').read_text().splitlines()))
        for row, job in zip(timing, rows[group], strict=True):
            if row['case'] != job['task'][0] or row['different'] or any(
                    row.get(k, row['timings'].get(k)) != v for k,v in job['expected'].items()):
                raise ValueError('Replay mismatch')
            arms[arm][row['case']] = row
        caller = json.loads((folder/f'{i}.caller.json').read_text())
        if caller['candidate_dispatch'] != (arm=='B') or caller['case'] != 'caller':
            raise ValueError('Wrong dispatch')
        arms[arm][f'fresh{group}'] = caller
    for key, a in arms['A'].items():
        b = arms['B'][key]
        if (any(a.get(k)!=b.get(k) for k in ('sha256','route','finish','correct'))
                or any(a['timings'][k]!=b['timings'][k] for k in
                       ('prompt_n','predicted_n','draft_n','draft_n_accepted'))
                or any(r['timings']['cache_n'] for r in (a,b))):
            raise ValueError('Mismatched outputs or settings')
    for arm, samples in arms.items():
        logs = [r for i, tag in enumerate(ORDER) if arm==tag
                for r in csv.DictReader((folder/f'{i}.csv').read_text().splitlines())]
        result[arm] = dict(long=rate(samples,LONG), edits=rate(samples,EDITS),
                           max_C=max(float(r['max_C']) for r in logs),
                           min_MiB=min(int(r['available_MiB']) for r in logs),
                           first_s=[samples[name]['first_s'] for name in LONG])
        for label in ('repeat','fresh'):
            result[arm][label] = [r['finish']=='stop' and r['correct'] is True
                                  for k,r in samples.items() if k.startswith(label)]
    return result


if __name__ == '__main__':
    if len(sys.argv)==3:
        build(Path(sys.argv[1]),sys.argv[2])
    else:
        print(json.dumps(evaluate(Path(sys.argv[1])),indent=2))
