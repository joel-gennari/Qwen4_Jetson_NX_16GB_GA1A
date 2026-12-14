"""Test a fixed ruler for long strings, independent of their contents."""
import json
from pathlib import Path
import sys

from quality.quiz48.runs import question
from .bench import checked, stage


def marked(prompt):
    instruction, data = prompt.rsplit('The string is ', 1)
    blocks = [f'{i+1} {data[i:i+10]}' for i in range(0, len(data), 10)]
    return (instruction + 'The original string is split into blocks of ten characters, '
            'except possibly the last. Each line starts with the position of its first '
            'letter. Ignore line breaks, spaces and position labels. Runs can span lines.\n'
            + '\n'.join(blocks))


def jobs():
    tasks = []
    for seed in range(4814, 4818):
        text = question(seed)['prompt']
        pair = [['raw', text, 512], ['marked', marked(text), 512]]
        arms = pair[1:] if seed == 4814 else (pair if seed % 2 else pair[::-1])
        tasks.append(dict(id=seed, requests=arms))
    return tasks


def score(answer, target, stopped):
    parts = [s.strip() for s in answer.strip().split(',')]
    expected = target.split(',')
    valid = stopped and len(parts) == len(expected) and all(
        s.isascii() and s.isdigit() for s in parts)
    correct = sum(a == b for a, b in zip(parts, expected)) if valid else 0
    return dict(exact=stopped and answer.strip() == target, valid=valid, matching=correct)


if __name__ == '__main__':
    root = Path(sys.argv[2])
    if sys.argv[1] == 'prepare':
        stage(root, jobs())
    else:
        guard, rows, answers = checked(root, jobs())
        for row, answer in zip(rows, answers):
            row.update(score(answer, question(row['id'])['scan'], row['finish'] == 'stop'))
        print(json.dumps(dict(guard=guard, rows=rows), indent=2))
