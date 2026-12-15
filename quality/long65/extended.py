"""Freeze fresh tasks and compare reviewers on matched, deliberately changed drafts."""
import hashlib
import json
from pathlib import Path
import random
import shutil
import sys

from chat.specialists import FORMAT_REMINDER
from quality.clarify31.report import guard
from quality.distill64.report import grade
from quality.review27.client import digest
from . import challenges, confirmation, evaluator, screen, trial

OUT = trial.OUT
NATURAL = ('mixed1', 'mixed2', 'mixed3', 'confirm1', 'confirm2')
PROBES = ('pairs1', 'pairs2')


def cases(group):
    if group in NATURAL:
        bank = challenges.CASES if group.startswith('mixed') else confirmation.CASES
        start = 6 * (int(group[-1]) - 1)
        return bank[start:start+6]
    if group not in PROBES:
        raise ValueError(group)
    # Keep both drafts for one case in different jobs. The inference client sees no labels.
    selected = [c for c in challenges.CASES if c['draft']]
    bank = [dict(c, changed=(i % 2 == PROBES.index(group))) for i, c in enumerate(selected)]
    random.Random(65 + PROBES.index(group)).shuffle(bank)
    return bank


def jobs(group):
    for i, c in enumerate(cases(group)):
        job = dict(id=c['id'], turns=list(c['turns']), fixed=c['fixed'])
        if group in PROBES:
            draft = c['draft']
            if c['changed']:
                if draft.count(c['before']) != 1:
                    raise ValueError('Ambiguous edit')
                draft = draft.replace(c['before'], c['after'])
            job.update(draft=draft, reverse=i % 2 == 1)
        else:
            job.update(direct_first=i % 2 == 0, checked_first=i % 4 in (1, 2),
                       reminder=FORMAT_REMINDER)
        yield job


def build(root, group):
    batch = list(jobs(group))
    trial.build(root, 'smoke')
    shutil.copyfile(screen.__file__, root/'workflow.py')
    shutil.copyfile(evaluator.__file__, root/'evaluator.py')
    (root/'jobs.json').write_text(json.dumps(batch, indent=2))
    manifest = root/'inputs.sha256'
    manifest.write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n'
        for p in sorted(root.iterdir()) if p != manifest))


def collect(root, group):
    batch = list(jobs(group))
    if json.loads((root/'jobs.json').read_text()) != batch:
        raise ValueError('Changed jobs')
    rows = map(json.loads, (root/'rows.jsonl').read_text().splitlines())
    answers = map(json.loads, (root/'answers.private').read_text().splitlines())
    returned = iter(zip(rows, answers, strict=True))
    results = []
    for case, job in zip(cases(group), batch, strict=True):
        calls = {}
        item = dict(id=case['id'], category=case['category'], calls=calls)
        if group in PROBES:
            item['changed'] = case['changed']

        def verify(stage, body):
            row, text = next(returned)
            if (row['stage'] != stage or row['id'] != job['id']
                    or row['prompt_sha256'] != screen.fingerprint(body)
                    or row['answer_sha256'] != digest(text)
                    or row['budget'] != body['reasoning_budget_tokens']
                    or not row['thought'] or row['cache_n'] != 0 or row['wall_s'] <= 0
                    or row['finish'] not in ('stop', 'length')
                    or not 0 < row['prompt_n'] <= 32768 - body['max_tokens']
                    or not 0 < row['predicted_n'] <= body['max_tokens']):
                raise ValueError('Call mismatch')
            if stage in ('evaluate', 'standard', 'source'):
                row['decision'] = evaluator.decide('', text, row['finish'])[0]
            elif stage == 'interpret':
                row['blocked'] = evaluator.base.blocked(text, row['finish'])
            else:
                row['grade'] = grade(text, row['finish'], case['expected'])
            calls[stage] = row
            return text, row['finish']

        screen.run(job, verify)
        if calls.get('evaluate', {}).get('decision') == 'keep':
            solved, = [k for k in ('checked', 'distilled') if k in calls]
            item['shared'] = solved
        results.append(item)
    if next(returned, None) is not None:
        raise ValueError('Extra call')
    return dict(guard=guard(root), results=results)


def effective(item, arm):
    key = item.get('shared', arm) if arm in ('distilled', 'checked') else arm
    return item['calls'].get(key, {}).get('grade', 'blocked')


if __name__ == '__main__':
    mode, path, name = sys.argv[1:]
    if mode == 'build':
        build(Path(path), name)
    elif mode == 'collect':
        data = collect(Path(path), name)
        with (OUT/(name+'.json')).open('x') as f:
            print(json.dumps(data, indent=2), file=f)
        for item in data['results']:
            print(item['id'], item.get('changed'), {k: c.get('grade', c.get('decision'))
                                                  for k, c in item['calls'].items()})
    else:
        raise ValueError(mode)
