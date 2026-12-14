"""A comparison of strict output instructions on fresh HTML and CSS tasks."""
import json
from pathlib import Path
import sys

from .prompts import FORMAT, focused
from .snippets import CASES, grade
from .trial import prepare, read


def jobs():
    result = []
    for i, case in enumerate(CASES):
        variants = [('direct', ''), ('format', FORMAT), ('focused', focused('frontend'))]
        start = i % 3
        requests = [[name, case['question'] + ('\n\n' + s if s else ''), 3048]
                    for name, s in variants[start:] + variants[:start]]
        result.append(dict(id=case['id'], requests=requests))
    return result


def report(root):
    data, pairs = read(root, jobs())
    for (key, _), (row, answer) in pairs.items():
        case = next(c for c in CASES if c['id'] == key)
        row['failures'] = grade(case, answer) if row['finish'] == 'stop' else ['cutoff']
    return data


if __name__ == '__main__':
    root = Path(sys.argv[2])
    if sys.argv[1] == 'prepare':
        prepare(root, jobs())
    else:
        print(json.dumps(report(root), indent=2))
