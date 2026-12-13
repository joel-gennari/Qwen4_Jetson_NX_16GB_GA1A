"""Post-trial diagnostic for the reviewed synthetic alerts answers only."""
import json
from pathlib import Path
import sys

from quality.direct25.grade import replacement
from quality.grade import grade
from quality.refinement30.prepare import ARMS, notes_from, outputs, solving
from quality.refinement30.test_independent import expected


def check(root):
    n = 2**53 + 3
    cases = [([n, n + 1], 1), ([n, n], 1), ([n, n + 2], 1)]
    tests = [(args, expected(*args)['alerts']) for args in cases]
    rows = {}
    for row, answer in outputs(root/'solve', solving(notes_from(root/'prep'))):
        if row['name'] != 'alerts':
            continue
        src = replacement('alerts', answer)
        if not src or row['finish'] != 'stop':
            raise ValueError('Unexpected answer')
        rows[row['arm']] = dict(answer_sha256=row['answer_sha256'], checks=grade('alerts', src, tests))
    if rows.keys() != set(ARMS):
        raise ValueError('Missing arm')
    return dict(prior_reading=str(n), increments=[1, 0, 2], expected=[value for _, value in tests], rows=rows)


if __name__ == '__main__':
    folder, destination = map(Path, sys.argv[1:])
    results = check(folder)
    with destination.open('x') as stream:
        print(json.dumps(results, indent=2), file=stream)
