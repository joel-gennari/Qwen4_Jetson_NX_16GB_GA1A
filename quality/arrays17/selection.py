"""Select a single development winner before fresh generation."""
import json
from pathlib import Path
import sys

from quality.arrays17.report import report


def control(out):
    rows = (out/'rows.jsonl').read_text().splitlines()[1:]
    return [(r['task'], r['values'], r['generated'], r['finish'])
            for r in map(json.loads, rows) if r['arm'] == 'off']


def select(base):
    baseline = control(base/'arrays')
    scores = {}
    for candidate in ('grammar', 'zero'):
        out = base/candidate
        result = report(out, candidate)
        if control(out) != baseline:
            raise ValueError('Control mismatch')
        if result['advance']:
            arm = result['arms'][candidate]
            scores[candidate] = (arm['solves'], -arm['wall_s'])
    return max(scores, key=scores.get, default=None)


if __name__ == '__main__':
    print(json.dumps({'selected': select(Path(sys.argv[1]))}))
