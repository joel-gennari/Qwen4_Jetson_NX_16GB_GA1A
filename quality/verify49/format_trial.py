"""Repeat only direct and general formatting on independent snippets."""
from pathlib import Path
import json
import sys

from .format_bank import CASES, grade
from .prompts import FORMAT
from .trial import prepare, read


def jobs():
    result = []
    for i, case in enumerate(CASES):
        text = case['question']
        pair = [['direct', text, 3048], ['format', text+'\n\n'+FORMAT, 3048]]
        result.append(dict(id=case['id'], requests=pair[::-1] if i % 2 else pair))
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
