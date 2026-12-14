"""Package the production clients without any references or model answers."""
import json
from pathlib import Path
import shutil
import sys

from quality.adaptive47.prepare import manifest
from quality.design48 import paths
from quality.design48.collect import guard
from quality.design48.bench import digest
from .live_bank import CASES, grade


def jobs():
    return [dict(id=c['id'], path=c['path'], question=c['question'], arm=arm)
            for i, c in enumerate(CASES)
            for arm in (('auto', 'local') if i % 2 else ('local', 'auto'))]


def prepare(root):
    paths.prepare(root)
    shutil.copyfile(Path(__file__).with_name('live_client.py'), root/'client.py')
    (root/'jobs.json').write_text(json.dumps(jobs(), indent=2))
    manifest(root)


def report(root):
    limits = guard(root)
    rows = [json.loads(line) for line in (root/'rows.jsonl').read_text().splitlines()]
    answers = (root/'answers.private').read_text().splitlines()
    if not len(rows) == len(jobs()) == len(answers):
        raise ValueError('Missing pairs')
    for job, row, raw in zip(jobs(), rows, answers):
        if (any(row[k] != job[k] for k in ('id', 'path', 'arm')) or digest(raw) != row['pair_sha256']):
            raise ValueError('Unmatched request')
        original, suggestion = json.loads(raw)
        case = next(c for c in CASES if c['id'] == job['id'])
        row['expected'] = case['skill']
        row['first'] = grade(case, original) if row['finish'] == 'stop' else [row['finish']]
        row['second'] = grade(case, suggestion) if suggestion is not None else None
    return dict(guard=limits, rows=rows)


if __name__ == '__main__':
    root = Path(sys.argv[2])
    if sys.argv[1] == 'prepare':
        prepare(root)
    else:
        print(json.dumps(report(root), indent=2))
