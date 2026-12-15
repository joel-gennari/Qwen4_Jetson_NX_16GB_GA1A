"""Change only the evaluator system prompt, retaining the original controls."""
from pathlib import Path
import hashlib
import json
import shutil
import sys

from chat.specialists import FORMAT_REMINDER
from quality.clarify31.report import guard
from quality.distill64.report import grade
from quality.review27.client import digest
from . import evaluate, evaluator, extended, recheck_client, screen
from .analysis import read

OUT = evaluate.OUT
GROUPS = ('known', 'fresh', *extended.NATURAL)


def cases(group):
    return evaluate.cases(group) if group in ('known', 'fresh') else extended.cases(group)


def jobs(group, root):
    if group not in GROUPS:
        raise ValueError(group)
    previous = root.parent/group
    texts = {digest(s): s for s in map(json.loads, (previous/'answers.private').read_text().splitlines())}
    for case, row in zip(cases(group), read(group), strict=True):
        if row['id'] != case['id']:
            raise ValueError('Mismatched evidence')
        calls = row['calls']
        handoff = calls['interpret']
        if handoff['blocked']:
            raise ValueError('Blocked interpreter')
        draft = texts[handoff['answer_sha256']].strip()
        job = dict(id=case['id'], turns=list(case['turns']), fixed=case['fixed'],
                   reminder=FORMAT_REMINDER, draft=draft, reverse=False,
                   standard=calls['evaluate']['prompt_sha256'],
                   solver=calls[row.get('shared', 'distilled')]['prompt_sha256'])
        messages = evaluator.base.attach(evaluator.base.single(draft), job['fixed'])
        guided = [dict(role='system', content=FORMAT_REMINDER), *messages]
        if screen.fingerprint(evaluator.base.request(guided, 1536)) != job['solver']:
            raise ValueError('Changed solver request')
        recheck_client.run(job, lambda k, b: ('KEEP', 'stop'))
        yield job


def build(root, group):
    batch = list(jobs(group, root))
    extended.build(root, 'mixed1')
    shutil.copyfile(screen.__file__, root/'screen.py')
    shutil.copyfile(recheck_client.__file__, root/'workflow.py')
    (root/'jobs.json').write_text(json.dumps(batch, indent=2))
    manifest = root/'inputs.sha256'
    manifest.write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
        for p in sorted(root.iterdir()) if p != manifest))


def collect(root, group):
    batch = list(jobs(group, root))
    if json.loads((root/'jobs.json').read_text()) != batch:
        raise ValueError('Incorrect jobs')
    rows = map(json.loads, (root/'rows.jsonl').read_text().splitlines())
    answers = map(json.loads, (root/'answers.private').read_text().splitlines())
    returned = iter(zip(rows, answers, strict=True))
    results = []
    for case, job, prior in zip(cases(group), batch, read(group), strict=True):
        calls = {}

        def replay(stage, body):
            row, text = next(returned)
            if (row['stage'] != stage or row['id'] != case['id']
                    or row['prompt_sha256'] != screen.fingerprint(body)
                    or row['answer_sha256'] != digest(text)
                    or row['budget'] != body['reasoning_budget_tokens']
                    or not row['thought'] or row['cache_n'] != 0 or row['wall_s'] <= 0
                    or row['finish'] not in ('stop', 'length')
                    or not 0 < row['prompt_n'] <= 32768 - body['max_tokens']
                    or not 0 < row['predicted_n'] <= body['max_tokens']):
                raise ValueError('Invalid telemetry')
            if stage == 'source':
                row['decision'] = evaluator.decide(job['draft'], text, row['finish'])[0]
            else:
                row['grade'] = grade(text, row['finish'], case['expected'])
            calls[stage] = row
            return text, row['finish']

        recheck_client.run(job, replay)
        unchanged = 'revised' not in calls and calls['source']['decision'] in ('keep', 'replace')
        score = extended.effective(prior, 'distilled') if unchanged else calls.get('revised', {}).get('grade', 'blocked')
        results.append(dict(id=case['id'], calls=calls, unchanged=unchanged, score=score))
    if next(returned, None) is not None:
        raise ValueError('Extra call')
    return dict(guard=guard(root), results=results)


if __name__ == '__main__':
    mode, path, name = sys.argv[1:]
    if not name.startswith('v'):
        raise ValueError(name)
    if mode == 'build':
        build(Path(path), name[1:])
    elif mode == 'collect':
        data = collect(Path(path), name[1:])
        with (OUT/(name+'.json')).open('x') as f:
            print(json.dumps(data, indent=2), file=f)
        for item in data['results']:
            print(item['id'], item['unchanged'], {'decision': item['calls']['source']['decision'],
                                                 'grade': item['score']})
    else:
        raise ValueError(mode)
