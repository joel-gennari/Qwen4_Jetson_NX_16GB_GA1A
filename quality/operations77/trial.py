"""Score matched cold requests. Keep model output in the private run directory."""
import json
from pathlib import Path
import sys

from quality.calculation51 import calculator
from quality.tools74 import live
from quality.tools74.callers import grade
from .questions import examples


def jobs():
    result = []
    for i, (question, _) in enumerate(examples()):
        turns = [['direct', question, 512], ['tool', calculator.prompt(question), 512]]
        result.append(dict(id=str(i), requests=turns[::-1] if i % 2 else turns))
    return result


def outcome(question, expected, row, text):
    if row['finish'] != 'stop':
        return 'cutoff'
    if row['arm'] == 'tool':
        text = calculator.run(question, text)
        if text is None:
            return 'invalid_call'
    if grade(text, expected):
        return 'pass'
    try:
        values = json.loads(text)
    except (ValueError, RecursionError):
        return 'format'
    if type(values) is not list or not all(type(v) is int for v in values):
        return 'format'
    return 'incorrect'


def score(work):
    guard, rows, answers = live.run(work, jobs())
    tasks = list(examples())
    for row, text in zip(rows, answers):
        row['outcome'] = outcome(*tasks[int(row['id'])], row, text)
    return dict(guard=guard, rows=rows)


if __name__ == '__main__':
    print(json.dumps(score(Path(sys.argv[1])), indent=2))
