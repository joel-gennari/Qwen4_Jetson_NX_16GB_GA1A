"""Package public prompts only. Score the private answer pairs on the grading host."""
import json
import re
from fractions import Fraction
from pathlib import Path
import shutil

from quality.adaptive47.prepare import manifest
from quality.design48.bench import digest
from quality.design48.collect import guard
from quality.verify49 import live

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE.parent/'quiz48'/'observations.json'


def cases():
    return [c for c in json.loads(QUESTIONS.read_text()) if c['model'] == 'Opus 5 Medium']


def jobs():
    return [dict(id=c['seed'], arm=arm, question=c['prompt'])
            for i, c in enumerate(cases())
            for arm in (('auto', 'local') if i % 2 else ('local', 'auto'))]


def prepare(root):
    live.prepare(root)
    (root/'jobs.json').write_text(json.dumps(jobs(), indent=2))
    (root/'client.py').rename(root/'helpers.py')
    shutil.copyfile(HERE/'client.py', root/'client.py')
    manifest(root)


def reference(case):
    left, right = {
        4802: ('enumeration', 'dynamic'), 4811: ('enumeration', 'dynamic'),
        4812: ('enumeration', 'weighted'), 4813: ('slice', 'scan'),
        4814: ('generated', 'scan'),
    }[case['seed']]
    if case[left] != case[right]:
        raise ValueError('References disagree')
    return str(case[left])


def grade(case, text):
    if text is None:
        return 'missing'
    value = text.strip()
    if case['seed'] == 4814:
        value = value.replace(', ', ',')
    expected = reference(case)
    if value == expected:
        return 'pass'
    if value in ('**'+expected+'**', '`'+expected+'`', '```\n'+expected+'\n```'):
        return 'wrapper'
    # Post-run diagnostic only. An equivalent unreduced answer still fails.
    if case['seed'] == 4812 and re.fullmatch(r'[0-9]{1,20}/[1-9][0-9]{0,19}', value):
        if Fraction(value) == Fraction(expected):
            return 'unreduced'
    return 'miss'


def shape(case, text):
    """Describe visible response structure, never use it for partial credit."""
    value = (text or '').strip()
    if not value:
        return 'missing'
    patterns = {4802: r'[0-9]+', 4811: r'[0-9]+', 4812: r'[0-9]+/[0-9]+',
                4813: r'[a-z]+', 4814: r'[0-9]+(?:, ?[0-9]+)*'}
    if not re.fullmatch(patterns[case['seed']], value):
        return 'other format'
    if case['seed'] == 4813:
        return f'{len(value)} letters'
    if case['seed'] == 4814:
        return f'{1 + value.count(",")} runs'
    return 'fraction' if case['seed'] == 4812 else 'integer'


def report(root):
    limits = guard(root)
    rows = [json.loads(line) for line in (root/'rows.jsonl').read_text().splitlines()]
    pairs = (root/'answers.private').read_text().splitlines()
    if not len(rows) == len(pairs) == len(jobs()) or json.loads((root/'jobs.json').read_text()) != jobs():
        raise ValueError('Missing or altered requests')
    bank = {c['seed']: c for c in cases()}
    for job, row, raw in zip(jobs(), rows, pairs):
        if any(job[k] != row[k] for k in ('id', 'arm')) or digest(raw) != row['pair_sha256']:
            raise ValueError('Unmatched answer pair')
        first, second = json.loads(raw)
        case = bank[row['id']]
        row['prompt_sha256'] = digest(job['question'])
        row['first'] = grade(case, first) if row['finish'] == 'stop' else row['finish']
        row['second'] = grade(case, second) if row['review'] in ('same', 'different') else 'missing'
        row['formats'] = [shape(case, reply) for reply in (first, second)]
    return dict(guard=limits, rows=rows)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('prepare', 'report'))
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare(args.root)
    else:
        print(json.dumps(report(args.root), indent=2))
