"""Render synthetic requests on the grading host. Only public text goes to the device."""
import argparse
import json
from pathlib import Path


def render(name, params, spec, broken, examples=()):
    checks = ''.join(f"\nassert {name}({', '.join(map(repr, args))}) == {want!r}"
                     for args, want in examples)
    return (f"Fix this Python function. {spec}\n"
            f"\n```python\ndef {name}({params}):\n    return {broken}{checks}\n```\n"
            "Reply with just one corrected return statement starting with return. "
            "Use the given parameters and basic Python builtins. No assignments, imports, "
            "lambdas, input mutation or explanation.")


def requests(tasks):
    for i, (name, params, spec, broken, examples, _) in enumerate(tasks):
        arms = [('plain', ()), ('examples', examples)]
        for arm, visible in (arms[::-1] if i % 2 else arms):
            yield dict(name=name, arm=arm, text=render(name, params, spec, broken, visible))


def bank(label):
    if label == 'development':
        from quality.repair18.development import TASKS
    elif label == 'confirmation':
        from quality.repair18.confirmation import TASKS
    else:
        raise ValueError('Unknown bank')
    return TASKS


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('label')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.output.open('x') as out:
        for request in requests(bank(args.label)):
            print(json.dumps(request), file=out)
