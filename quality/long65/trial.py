"""Stage a synthetic bank and verify all returned rows against the frozen requests."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

from chat.specialists import FORMAT_REMINDER
from quality.clarify31.report import guard
from quality.distill64 import prepare, report
from quality.review27.client import digest
from . import workflow

OUT = Path('results/2026-12-15/lab-65')
GROUPS = ('smoke', 'dictation', 'medium', 'long')
ARMS = ('direct','distilled','both')


def cases(group):
    if group == 'smoke':
        return (dict(id='stamp', category='smoke', turns=(
            'Use only labels marked sealed. Start with the earliest.',
            'Actually choose the last one that qualifies. Reply only with its exact label.'),
            fixed='T7 sealed\nT8 sealed\nT9 open', expected='T8'),)
    if group == 'dictation':
        from .narrative import CASES
        return CASES
    from .history import histories
    return histories(group)


def jobs(group):
    for i, case in enumerate(cases(group)):
        yield dict(id=case['id'], turns=list(case['turns']), fixed=case['fixed'],
                   direct_first=i == int(group == 'long'), both_first=i == int(group != 'medium'),
                   reminder=FORMAT_REMINDER)


def build(root, group):
    batch = list(jobs(group))
    prepare.build(root, 'smoke')
    (root/'workflow.py').rename(root/'base.py')
    shutil.copyfile(workflow.__file__, root/'workflow.py')
    (root/'jobs.json').write_text(json.dumps(batch, indent=2))
    manifest = root/'inputs.sha256'
    manifest.write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
        for p in sorted(root.iterdir()) if p != manifest))


def collect(root, group):
    health = guard(root)
    batch = list(jobs(group))
    if json.loads((root/'jobs.json').read_text()) != batch:
        raise ValueError('Changed job list')
    rows = map(json.loads, (root/'rows.jsonl').read_text().splitlines())
    answers = map(json.loads, (root/'answers.private').read_text().splitlines())
    records = iter(zip(rows, answers, strict=True))
    results = []
    for case, job in zip(cases(group), batch, strict=True):
        calls = {}

        def replay(stage, body):
            row, text = next(records)
            if (row['stage'] != stage or row['id'] != job['id']
                    or row['prompt_sha256'] != workflow.fingerprint(body)
                    or row['answer_sha256'] != digest(text)
                    or row['budget'] != body['reasoning_budget_tokens']
                    or not row['thought'] or row['cache_n'] or row['wall_s'] <= 0
                    or row['finish'] not in ('stop','length') or row['prompt_n'] <= 0
                    or row['prompt_n'] + body['max_tokens'] > 32768
                    or not 0 < row['predicted_n'] <= body['max_tokens']):
                raise ValueError('Invalid call or telemetry')
            if stage == 'interpret':
                row['words'] = len(text.split())
                row['blocked'] = workflow.base.blocked(text, row['finish'])
            else:
                row['grade'] = report.grade(text, row['finish'], case['expected'])
            calls[stage] = row
            return text, row['finish']

        workflow.run(job, replay)
        results.append(dict(id=case['id'], words=len(' '.join(job['turns']).split()), calls=calls))
    if next(records, None) is not None:
        raise ValueError('Extra call')
    return dict(guard=health, results=results)


def summary(data):
    result = {}
    for item in data['results']:
        calls = item['calls']
        result[item['id']] = dict(
            words=item['words'], distilled_words=calls['interpret']['words'],
            tokens={k:c['prompt_n'] for k,c in calls.items()},
            scores={k:calls.get(k,{}).get('grade','blocked') for k in ARMS},
            seconds={k:round(calls.get(k,{}).get('wall_s',0) +
                            (0 if k=='direct' else calls['interpret']['wall_s']),3) for k in ARMS})
    return result


if __name__ == '__main__':
    if len(sys.argv) == 1:
        print(json.dumps({k:summary(json.loads((OUT/(k+'.json')).read_text()))
                          for k in GROUPS},indent=2))
    else:
        mode, path, name = sys.argv[1:]
        if name not in GROUPS:
            raise ValueError(name)
        if mode == 'build':
            build(Path(path), name)
        elif mode == 'collect':
            data = collect(Path(path), name)
            with (OUT/(name+'.json')).open('x') as f:
                print(json.dumps(data, indent=2), file=f)
            print(json.dumps(summary(data), indent=2))
        else:
            raise ValueError(mode)
