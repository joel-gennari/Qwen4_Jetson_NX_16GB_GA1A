"""Grade only the manually reviewed, synthetic replies in a completed job."""
import csv
import json
from pathlib import Path
import sys
from time import monotonic

from quality.direct25.client import digest
from quality.direct25.grade import new_grade, partners, previous_grade
from quality.direct25.prepare import read
from quality.selective28.sweep import TASKS, check, schedule


def grade(private, prior):
    if (private/'exit').read_text().strip() != '0':
        raise ValueError('Unsuccessful dispatch')
    with (private/'guard.csv').open() as stream:
        samples = list(csv.DictReader(stream))
    rows = read(private/'rows.jsonl')
    answers = read(private/'answers.private')
    expected = [(name, mode) for name, mode, _ in schedule([(name, {}) for name in TASKS])]
    if [(row['name'], row['mode']) for row in rows] != expected:
        raise ValueError('Changed order')
    paired = dict(partners(prior))
    for row, answer in zip(rows, answers, strict=True):
        check(row)
        name = row['name']
        if digest(answer) != row['answer_sha256']:
            raise ValueError('Changed answer')
        start = monotonic()
        args = (name, answer, row['finish'] == 'length')
        result = previous_grade(*args, paired[name]) if name in paired else new_grade(*args)
        row.update(result, grade_s=round(monotonic()-start, 6))
    return dict(library_sha256=(private/'library.sha256').read_text().strip(),
                load_s=int((private/'load').read_text()), samples=len(samples),
                max_C=max(float(s['max_C']) for s in samples),
                min_MiB=min(int(s['available_MiB']) for s in samples), rows=rows)


if __name__ == '__main__':
    data = grade(Path(sys.argv[1]), Path(sys.argv[2]))
    with Path(sys.argv[3]).open('x') as output:
        print(json.dumps(data, indent=2), file=output)
