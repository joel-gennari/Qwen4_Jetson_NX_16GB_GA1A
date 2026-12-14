"""Compare the formatting reminder and the existing review wording separately."""
from pathlib import Path
import json
import sys

from chat import answer_check
from quality.design48.literal import CASES as OLD
from .trial import (CASES, grade, decisions_report, solvers, digest, branches,
                    prepare, read, focused)
from .prompts import FORMAT


def controls(root):
    data = decisions_report(root)
    for split in ('dev', 'fresh'):
        cases = [case for case in CASES if case['split'] == split]
        _, pairs = read(root/split, solvers(data, cases))
        for i, case in enumerate(cases):
            text = case['question']
            key = case['id']
            token = digest(branches(data, case)['adaptive'])[:12]
            original = pairs[key, token][1]
            requests = [['format', text+'\n\n'+FORMAT, 3048],
                        ['ordinary', answer_check.prompt(text, original), 2560]]
            yield dict(id=key, requests=requests if i % 2 else requests[::-1])


def literal():
    for i, (key, text, _) in enumerate(OLD):
        pair = [['format', text+'\n\n'+FORMAT, 3048],
                ['focused', text+'\n\n'+focused('frontend'), 3048]]
        yield dict(id=key, requests=pair if i % 2 else pair[::-1])


def run(op, root, split):
    jobs = list(literal() if split == 'literal' else controls(root))
    if op == 'prepare':
        prepare(root/split, jobs)
        return
    data, pairs = read(root/split, jobs)
    previous = {key: ref for key, _, ref in OLD}
    cases = {c['id']: c for c in CASES}
    for (key, _), (row, answer) in pairs.items():
        if split == 'literal':
            errors = [] if answer.strip() == previous[key] else ['snippet']
            row['split'] = 'replay'
        else:
            errors = grade(cases[key], answer)
            row['split'] = cases[key]['split']
        row['failures'] = errors if row['finish'] == 'stop' else ['cutoff']
    print(json.dumps(data, indent=2))


if __name__ == '__main__':
    run(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
