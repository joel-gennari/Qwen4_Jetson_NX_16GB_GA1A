"""Generate an initial repair or an independent retry using only public information."""
import argparse
import json
from pathlib import Path

from quality.repair18.prompts import render

TOOLS = (
    "\nAllowed builtins only: abs all any bool chr dict divmod enumerate filter float "
    "frozenset int isinstance len list map max min next ord pow range reversed round set "
    "slice sorted str sum tuple zip iter. Allowed methods only: bit_count copy count "
    "difference endswith find get index intersection isalpha isdigit items join keys lower "
    "split startswith strip union upper values."
)


def prompt(name, params, spec, broken=None, examples=()):
    if broken is not None:
        return render(name, params, spec, broken) + TOOLS
    if len(examples) != 2:
        raise ValueError('Supply two public examples for a retry')
    return render(name, params, spec, '...', examples).replace(
        'Fix this Python function.', 'Rewrite this Python function from scratch.', 1) + TOOLS


def bank(label):
    if label == 'confirmation':
        from quality.repair18.confirmation import TASKS
    elif label == 'complexity':
        from quality.repair18.complexity import TASKS
    elif label == 'replication':
        from quality.repair18.replication import TASKS
    else:
        raise ValueError('Unknown bank')
    return TASKS


def requests(tasks):
    for i, (name, params, spec, broken, examples, _) in enumerate(tasks):
        arms = [('plain', prompt(name, params, spec, broken)),
                ('examples', prompt(name, params, spec, examples=examples))]
        for arm, text in (arms[::-1] if i % 2 else arms):
            yield dict(name=name, arm=arm, text=text)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('label')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.output.open('x') as out:
        for request in requests(bank(args.label)):
            print(json.dumps(request), file=out)
