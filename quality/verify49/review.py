"""Compare ordinary and focused checks after full specialist guidance."""
import json
from pathlib import Path
import sys

from chat.answer_check import prompt
from .control import controls
from .trial import (CASES, branches, choices, decisions_report, digest, grade,
                    prepare, read, reviews, solvers, verify)


def inputs(root):
    data = decisions_report(root)
    for split in ('dev', 'fresh'):
        cases = [c for c in CASES if c['split'] == split]
        _, proposals = read(root/split, solvers(data, cases))
        for case in cases:
            key = case['id']
            text = case['question']
            variants = branches(data, case)
            answer = proposals[key, digest(variants['model'])[:12]][1]
            base = proposals[key, digest(variants['adaptive'])[:12]][1]
            yield case, answer, base, choices(data, case)


def jobs(root):
    pending = []
    for case, answer, base, selected in inputs(root):
        if answer == base:
            continue
        text = case['question']
        pair = [['ordinary', prompt(text, answer), 2560],
                ['review', verify(text, answer, selected), 2560]]
        pending.append(dict(id=case['id'], requests=pair if len(pending) % 2 else pair[::-1]))
    return pending


def report(root):
    previous = {}
    data = decisions_report(root)
    for split in ('dev', 'fresh'):
        cases = [c for c in CASES if c['split'] == split]
        _, first = read(root/split, solvers(data, cases))
        previous.update(read(root/(split+'check'), reviews(data, cases, first))[1])
    previous.update(read(root/'controls', list(controls(root)))[1])
    record, extra = read(root/'full', jobs(root))
    results = []
    for case, answer, base, selected in inputs(root):
        scores = {}
        for arm in ('ordinary', 'review'):
            row, output = (previous if answer == base else extra)[case['id'], arm]
            text = (prompt(case['question'], answer) if arm == 'ordinary'
                    else verify(case['question'], answer, selected))
            if row['prompt_sha256'] != digest(text):
                raise ValueError('Unexpected reuse')
            scores[arm] = grade(case, output) if row['finish'] == 'stop' else ['cutoff']
        results.append(dict(id=case['id'], reused=answer == base, **scores))
    return dict(batch=record, results=results)


if __name__ == '__main__':
    root = Path(sys.argv[2])
    if sys.argv[1] == 'prepare':
        prepare(root/'full', jobs(root))
    else:
        print(json.dumps(report(root), indent=2))
