"""Generate the public prompts locally. Only public outcomes determine retry eligibility."""
import argparse
import importlib
import json
from pathlib import Path

from quality.repair18 import rewrite

ROOT = Path(__file__).resolve().parents[2]/'results'/'2026-12-12'/'lab-19'
BANKS = ('logic', 'logic_check', 'projects', 'projects_check')
FENCE = chr(96)*3
RULES = ('Use ordinary Python, including local variables, loops and branches as needed. '
         'No imports, decorators, lambdas, input mutation or explanation. Preserve signatures. '
         'Return only complete function definitions in one Python code block.' + rewrite.TOOLS)


def bank(label):
    if label not in BANKS:
        raise ValueError('Unknown bank')
    return importlib.import_module('quality.round19.' + label).TASKS


def fresh(name, params, spec, examples):
    checks = '\n'.join(f"assert {name}({', '.join(map(repr, args))}) == {expected!r}"
                       for args, expected in examples)
    return (f'Rewrite this Python function from scratch. {spec}\n{FENCE}python\n'
            f'def {name}({params}):\n    pass\n{checks}\n{FENCE}\n'
            'Implement the general rule and check boundaries. ' + RULES)


def joint(name, issue, functions, caller):
    text = f'Fix both Python files for {name}. {issue}\n'
    for fn, params, spec, broken in functions:
        text += f'{FENCE}python\n# {fn}.py\n# {spec}\ndef {fn}({params}):\n    return {broken}\n{FENCE}\n'
    params, expr = caller
    return (text + f'{FENCE}python\n# pipeline.py (read only)\ndef process({params}):\n'
            f'    return {expr}\n{FENCE}\n'
            'Supply both corrected functions in file order. Omit the caller. ' + RULES)


def job(name, arm, text, part=0):
    return dict(name=name, arm=arm, part=part, text=text)


def public(result):
    return result['checks'][:2] == ['pass', 'pass']


def initial(label):
    if label.startswith('logic'):
        for r in rewrite.requests(bank(label)):
            yield job(**r)
    else:
        for name, issue, a, b, caller in bank(label):
            yield job(name, 'patch', joint(name, issue, (a[:4], b[:4]), caller[:2]))


def followup(label, first):
    for i, task in enumerate(bank(label)):
        name = task[0]
        if label.startswith('logic'):
            if any(public(r['results'][0]) for r in first if r['name'] == name):
                continue
            yield job(name, 'rewrite', fresh(*task[:3], task[4]))
        else:
            _, issue, a, b, caller = task
            outcomes = first[i]['results']
            if all(map(public, outcomes)):
                continue
            broken = [n for n in (0, 1) if not public(outcomes[n])] or [0, 1]
            retry = job(name, 'repeat', joint(name, issue, (a[:4], b[:4]), caller[:2]))
            if i % 2 == 0:
                yield retry
            for n in broken:
                fn = (a, b)[n]
                yield job(name, 'rewrite', fresh(*fn[:3], fn[4]), n)
            if i % 2:
                yield retry


def read(path):
    return list(map(json.loads, path.read_text().splitlines()))


def jobs(label, stage):
    if stage == 'first':
        return list(initial(label))
    return list(followup(label, read(ROOT/label/'first.jsonl')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('label', choices=BANKS)
    parser.add_argument('stage', choices=['first', 'next'])
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.output.open('x') as output:
        for item in jobs(args.label, args.stage):
            print(json.dumps(item), file=output)
