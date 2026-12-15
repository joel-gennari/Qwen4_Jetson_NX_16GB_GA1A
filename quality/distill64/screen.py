"""Longer stress cases. Charge the right interpreter to each solver."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

from chat.specialists import FORMAT_REMINDER
from quality.clarify31.report import guard
from quality.review27.client import digest
from . import compact, prepare, report, workflow
from .stress import CASES


def jobs():
    arms = ['direct', 'distilled', 'compact']
    for i, case in enumerate(CASES):
        yield dict(id=case['id'], turns=list(case['turns']), fixed=case['fixed'],
                   order=arms[i%3:] + arms[:i%3], reminder=FORMAT_REMINDER)


def build(work):
    # Start with the qualified transport and client, then replace both job and workflow.
    prepare.build(work, 'smoke')
    (work/'workflow.py').rename(work/'base.py')
    shutil.copyfile(compact.__file__, work/'workflow.py')
    (work/'inputs.sha256').unlink()
    (work/'jobs.json').write_text(json.dumps(list(jobs()), indent=2))
    (work/'inputs.sha256').write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n' for p in sorted(work.iterdir())))


def collect(root):
    health = guard(root)
    if json.loads((root/'jobs.json').read_text()) != list(jobs()):
        raise ValueError('Changed jobs')
    rows = map(json.loads, (root/'rows.jsonl').read_text().splitlines())
    answers = map(json.loads, (root/'answers.private').read_text().splitlines())
    records = iter(zip(rows, answers, strict=True))
    results = []
    for case, job in zip(CASES, jobs(), strict=True):
        calls = {}

        def replay(stage, body):
            row, text = next(records)
            if (row['stage'] != stage or row['id'] != case['id']
                    or row['prompt_sha256'] != workflow.fingerprint(body)
                    or row['answer_sha256'] != digest(text)
                    or row['budget'] != body['reasoning_budget_tokens']
                    or not row['thought'] or row['cache_n'] != 0 or row['wall_s'] <= 0
                    or row['finish'] not in ('length','stop') or row['prompt_n'] <= 0
                    or not 0 < row['predicted_n'] <= body['max_tokens']):
                raise ValueError('Invalid stress call or telemetry')
            if stage in ('interpret','shorten'):
                row['words'] = len(text.split())
                row['anchors_found'] = sum(s.lower() in text.lower() for s in case['anchors'])
                row['anchors'] = len(case['anchors'])
                row['blocked'] = workflow.blocked(text, row['finish'])
            else:
                row['grade'] = report.grade(text, row['finish'], case['expected'])
            calls[stage] = row
            return text, row['finish']

        compact.run(job, replay)
        results.append(dict(id=case['id'], calls=calls))
    if next(records, None) is not None:
        raise ValueError('Extra calls')
    return dict(guard=health, results=results)


def summary(data):
    result = report.summary(data, arms=('direct','distilled'))
    # Use identical accounting for the second pair, pointing to its own notes.
    pairs = []
    for item in data['results']:
        source = item['calls']
        calls = dict(direct=source['direct'], interpret=source['shorten'])
        if 'compact' in source:
            calls['distilled'] = source['compact']
        pairs.append(dict(id=item['id'], calls=calls))
    other = report.summary(dict(guard=data['guard'], results=pairs), arms=('distilled',))
    result['compact'] = other['distilled']
    result['compact_interpretation'] = other['interpretation']
    return result


if __name__ == '__main__':
    evidence = report.OUT/'stress.json'
    if len(sys.argv) == 1:
        print(json.dumps(summary(json.loads(evidence.read_text())), indent=2))
    elif sys.argv[1] == 'build':
        build(Path(sys.argv[2]))
    elif sys.argv[1] == 'collect':
        data = collect(Path(sys.argv[2]))
        with evidence.open('x') as stream:
            print(json.dumps(data, indent=2), file=stream)
    else:
        raise SystemExit('Use build or collect with a private directory, or no arguments to replay')
