"""Stage and verify private runs of guided direct, two-pass and three-pass workflows."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

from chat.specialists import FORMAT_REMINDER
from quality.clarify31.report import guard
from quality.distill64 import report
from quality.distill64.bank import CASES
from quality.review27.client import digest
from . import evaluator, fresh, trial

OUT = trial.OUT
GROUPS = ('proof', 'known', 'fresh', 'brook')
ARMS = ('direct', 'distilled', 'checked')


def cases(group):
    if group == 'proof':
        return trial.cases('smoke')
    if group == 'known':
        return tuple(c for c in CASES if c['id'] in ('kiln', 'seabirds', 'mural', 'byline'))
    if group == 'fresh':
        return fresh.CASES
    if group == 'brook':
        case = trial.cases('long')[1]
        return (dict(case, turns=case['turns'][::4]),)
    raise ValueError(group)


def jobs(group, root):
    for i, case in enumerate(cases(group)):
        job = dict(id=case['id'], fixed=case['fixed'], turns=list(case['turns']),
                   direct_first=i % 2 == 0, checked_first=i % 4 in (1, 2),
                   reminder=FORMAT_REMINDER)
        if group == 'brook':
            rows = json.loads((OUT/'long.json').read_text())['results']
            saved = rows[1]['calls']['interpret']
            drafts = [json.loads(a) for a in (root.parent/'long'/'answers.private').read_text().splitlines()
                      if digest(json.loads(a)) == saved['answer_sha256']]
            job['replay'], = drafts
        yield job


def build(root, group):
    batch = list(jobs(group, root))
    trial.build(root, 'smoke')
    shutil.copyfile(evaluator.__file__, root/'workflow.py')
    (root/'jobs.json').write_text(json.dumps(batch, indent=2))
    manifest = root/'inputs.sha256'
    manifest.write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
        for p in sorted(root.iterdir()) if p != manifest))


def collect(root, group):
    health = guard(root)
    batch = list(jobs(group, root))
    if json.loads((root/'jobs.json').read_text()) != batch:
        raise ValueError('Changed batch')
    rows = map(json.loads, (root/'rows.jsonl').read_text().splitlines())
    answers = map(json.loads, (root/'answers.private').read_text().splitlines())
    records = iter(zip(rows, answers, strict=True))
    results = []
    for case, job in zip(cases(group), batch, strict=True):
        calls = {}

        def replay(stage, body):
            row, text = next(records)
            if (row['stage'] != stage or row['id'] != case['id']
                    or row['prompt_sha256'] != evaluator.fingerprint(body)
                    or row['answer_sha256'] != digest(text)
                    or row['budget'] != body['reasoning_budget_tokens']
                    or not row['thought'] or row['cache_n'] != 0 or row['wall_s'] <= 0
                    or row['finish'] not in ('stop', 'length')
                    or not 0 < row['prompt_n'] <= 32768 - body['max_tokens']
                    or not 0 < row['predicted_n'] <= body['max_tokens']):
                raise ValueError('Unexpected call or telemetry')
            if stage == 'evaluate':
                row['decision'] = evaluator.decide('', text, row['finish'])[0]
            elif stage == 'interpret':
                row['blocked'] = evaluator.base.blocked(text, row['finish'])
            else:
                row['grade'] = report.grade(text, row['finish'], case['expected'])
            calls[stage] = row
            return text, row['finish']

        evaluator.run(job, replay)
        item = dict(id=case['id'], calls=calls)
        if group == 'known':
            previous = json.loads((report.OUT/(case['split']+'.json')).read_text())
            old = next(r for r in previous['results'] if r['id'] == case['id'])['calls']['interpret']
            item['same_draft'] = all(old[k] == calls['interpret'][k] for k in ('prompt_sha256', 'answer_sha256'))
        results.append(item)
    if next(records, None) is not None:
        raise ValueError('Extra record')
    return dict(guard=health, results=results)


def summary(data):
    def describe(calls):
        return dict(decision=calls.get('evaluate', {}).get('decision', 'blocked'),
                    scores={k: calls.get(k, {}).get('grade', 'blocked') for k in ARMS},
                    seconds={k: round(sum(calls[x]['wall_s'] for x in stages if x in calls), 3)
                             for k, stages in zip(ARMS, [('direct',), ('interpret', 'distilled'),
                                                        ('interpret', 'evaluate', 'checked')], strict=True)})
    return {r['id']: describe(r['calls']) for r in data['results']}


if __name__ == '__main__':
    if len(sys.argv) == 1:
        print(json.dumps({g: summary(json.loads((OUT/(g+'.json')).read_text())) for g in GROUPS}, indent=2))
    else:
        mode, path, group = sys.argv[1:]
        if mode == 'build':
            build(Path(path), group)
        elif mode == 'collect':
            data = collect(Path(path), group)
            with (OUT/(group+'.json')).open('x') as f:
                print(json.dumps(data, indent=2), file=f)
            print(summary(data))
        else:
            raise ValueError(mode)
