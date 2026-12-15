"""Repeat both longer-case solvers with the full ceiling on the same requests."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

from quality.clarify31.report import guard
from quality.review27.client import digest
from . import prepare, compact, reminded, report, screen
from .stress import CASES


def primary():
    return json.loads((report.OUT/'stress.json').read_text())


def jobs(original):
    evidence = primary()
    if screen.collect(original) != evidence:
        raise ValueError('Changed primary run')
    answers = iter(map(json.loads, (original/'answers.private').read_text().splitlines()))
    for i, (job, row) in enumerate(zip(screen.jobs(), evidence['results'], strict=True)):
        requests = {}

        def replay(stage, body):
            if stage in ('distilled','compact'):
                body.update(reasoning_budget_tokens=1536, max_tokens=2048)
                requests[stage] = body
            return next(answers), row['calls'][stage]['finish']

        compact.run(job, replay)
        order = ('compact','distilled') if i % 2 else ('distilled','compact')
        yield dict(id=job['id'], requests=[[k, requests[k]] for k in order if k in requests])


def build(work, source):
    batch = list(jobs(source))
    prepare.build(work,'smoke')
    shutil.copyfile(reminded.__file__, work/'workflow.py')
    (work/'jobs.json').write_text(json.dumps(batch, indent=2))
    manifest = work/'inputs.sha256'
    manifest.write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
        for p in sorted(work.iterdir()) if p != manifest))


def collect(work, source):
    health = guard(work)
    batch = list(jobs(source))
    if json.loads((work/'jobs.json').read_text()) != batch:
        raise ValueError('Changed jobs')
    expected = [(case, stage, body) for case, job in zip(CASES,batch,strict=True)
                for stage, body in job['requests']]
    calls = list(map(json.loads, (work/'rows.jsonl').read_text().splitlines()))
    replies = map(json.loads, (work/'answers.private').read_text().splitlines())
    for row, text, (case, stage, body) in zip(calls, replies, expected, strict=True):
        if (row['id'] != case['id'] or row['stage'] != stage or row['budget'] != 1536
                or row['prompt_sha256'] != reminded.fingerprint(body) or not row['thought']
                or row['answer_sha256'] != digest(text) or row['cache_n'] or row['wall_s'] <= 0
                or row['finish'] not in ('stop','length') or not 0 < row['predicted_n'] <= 2048):
            raise ValueError('Invalid replay')
        row['grade'] = report.grade(text,row['finish'],case['expected'])
    return dict(guard=health, calls=calls)


def summary(data):
    initial = {r['id']:r['calls'] for r in primary()['results']}
    result = {}
    for arm in ('distilled','compact'):
        rows = [r for r in data['calls'] if r['stage']==arm]
        result[arm] = dict(solved=sum(r['grade']=='pass' for r in rows),
                           changed=[r['id'] for r in rows if
                                    r['answer_sha256'] != initial[r['id']][arm]['answer_sha256']])
    return result


if __name__ == '__main__':
    path = report.OUT/'stress-full.json'
    if len(sys.argv) == 1:
        print(json.dumps(summary(json.loads(path.read_text())), indent=2))
    elif sys.argv[1] == 'build':
        build(Path(sys.argv[2]),Path(sys.argv[3]))
    elif sys.argv[1] == 'collect':
        data = collect(Path(sys.argv[2]),Path(sys.argv[3]))
        with path.open('x') as f:
            print(json.dumps(data, indent=2),file=f)
