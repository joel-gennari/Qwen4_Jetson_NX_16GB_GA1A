"""After text review only. Score private synthetic patches using the Round 25 Mac sandbox."""
import csv
import json
from pathlib import Path
import sys
from time import monotonic
from unittest.mock import patch

from quality.direct25 import grade
from quality.refinement30.cases import BANK, cases
from quality.refinement30.prepare import outputs, preparation, solving, notes_from


def collect(directory, jobs, score=False):
    with (directory/'guard.csv').open() as stream:
        guard = list(csv.DictReader(stream))
    rows = []
    with patch.object(grade, 'BANK', BANK), patch.object(grade, 'cases', cases):
        for row, answer in outputs(directory, jobs):
            if score:
                start = monotonic()
                verdict = grade.new_grade(row['name'], answer, row['finish'] == 'length')
                row.update(verdict, grade_s=round(monotonic()-start, 7))
            rows.append(row)
    return dict(samples=len(guard), max_C=max(float(g['max_C']) for g in guard),
                min_MiB=min(int(g['available_MiB']) for g in guard), rows=rows)


if __name__ == '__main__':
    work, target = map(Path, sys.argv[1:])
    result = dict(prep=collect(work/'prep', preparation()),
                  solve=collect(work/'solve', solving(notes_from(work/'prep')), score=True))
    with target.open('x') as stream:
        print(json.dumps(result, indent=2), file=stream)
