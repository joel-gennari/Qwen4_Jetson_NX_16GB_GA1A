"""Grade only inspected synthetic answers, using the restricted Mac worker."""
import csv
import json
from pathlib import Path
import sys
from time import monotonic
from unittest.mock import patch

from quality.review27.replicate import FRESH, initial, reviews

from quality.direct25.grade import new_grade
from quality.direct25.prepare import read
from quality.review27.prepare import digest, jobs


def grade(root, expected):
    if (root/'exit').read_text().strip() != '0':
        raise ValueError('Failed run')
    with (root/'guard.csv').open() as stream:
        guard = list(csv.DictReader(stream))
    rows = read(root/'rows.jsonl')
    answers = read(root/'answers.private')
    if json.loads((root/'requests.json').read_text()) != expected:
        raise ValueError('Changed input')
    for (name, first, data), row, answer in zip(expected, rows, answers, strict=True):
        if ((name, first, digest(data['messages'][0]['content']), digest(answer)) !=
                (row['name'], row['first_budget'], row['prompt_sha256'], row['answer_sha256'])):
            raise ValueError('Response mismatch')
        start = monotonic()
        score = new_grade(name, answer, row['finish'] == 'length')
        row.update(score, grade_s=round(monotonic()-start, 7))
    return dict(samples=len(guard), max_C=max(float(g['max_C']) for g in guard),
                min_MiB=min(int(g['available_MiB']) for g in guard), rows=rows)


if __name__ == '__main__':
    original, phase, reviewed, target = sys.argv[1:]
    if phase in ('first', 'repeat', 'repeat_short'):
        inputs = initial() if phase == 'first' else reviews(Path(original), 512 if phase == 'repeat_short' else 0)
        with patch('quality.direct25.grade.BANK', FRESH):
            result = grade(Path(reviewed), inputs)
    else:
        result = grade(Path(reviewed), list(jobs(Path(original), phase)))
    with Path(target).open('x') as out:
        print(json.dumps(result, indent=2), file=out)
