"""PYTHONPATH supplies the matcher. Output contains only labels and aggregate counts."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import specialists

HERE = Path(__file__).resolve().parent
CODES = {'design-critique': 'C', 'frontend': 'F', 'ux-writing': 'W'}


def tasks(bank):
    for line in (HERE / (bank+'.txt')).read_text().splitlines():
        label, question = line.split(' ', 1)
        yield label, question.replace(r'\n', '\n')


def predict(label, question):
    skill = specialists.select(question)
    if not skill:
        return 'G'
    assert skill['source'] == ('Manual' if label.startswith('M') else 'Automatic')
    return CODES[skill['key']]


def summary(bank):
    code = Path(specialists.__file__).read_text().split('\nCOMMANDS = ', 1)[1].split('\n    label, steps = ', 1)[0]
    groups = {key: Counter() for key in 'CFWGXM'}
    predictions = []
    for label, question in tasks(bank):
        expected = label[-1].replace('X', 'G')
        guess = predict(label, question)
        groups[label[0]]['total'] += 1
        if expected == guess:
            kind = 'correct'
        elif expected == 'G':
            kind = 'unnecessary'
        elif guess == 'G':
            kind = 'missed'
        else:
            kind = 'wrong_specialist'
        groups[label[0]][kind] += 1
        predictions.append(guess)
    return dict(rules_sha256=sha256(code.encode()).hexdigest(), groups=groups,
                predictions=''.join(predictions))


if __name__ == '__main__':
    bank, = sys.argv[1:]
    assert bank in ('dev', 'confirmation')
    print(json.dumps(summary(bank), indent=2))
