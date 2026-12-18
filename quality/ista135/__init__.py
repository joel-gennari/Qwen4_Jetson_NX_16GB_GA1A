"""Independent Round 135 multi-file tasks. Grade reviewed synthetic edits locally."""
import ast
import json
from pathlib import Path
from textwrap import indent

from quality.grade import grade as restricted
from .projects import digest, projects


PARTS = ('first', 'second', 'caller')
BANK = {job['name']: (job, modules, pipeline, checks)
        for job, modules, pipeline, checks in projects()}


def freeze():
    # Preserve prompt order, contents and independent expected values.
    return dict(prompts=digest([job for job, *_ in BANK.values()]),
                checks=digest({name: item[-1] for name, item in BANK.items()}))


def verify():
    if freeze() != json.loads(Path(__file__).with_name('freeze.json').read_text()):
        raise ValueError('Round 135 bank changed')


def bank(held):
    if held:
        from . import held as confirmation
        confirmation.verify()
        return confirmation.BANK
    verify()
    return BANK


def tasks(*, held=False):
    return [dict(job, files=job['files'].copy()) for job, *_ in bank(held).values()]


def counts(*, held=False):
    return {name: dict(zip(PARTS, map(len, item[-1]), strict=True)) for name, item in bank(held).items()}


def source(module, text):
    # Require a single complete function in an actual file, without Markdown,
    # imports or unrelated top-level statements. Never load a candidate module.
    try:
        root = ast.parse(text)
        if len(root.body) != 1:
            return None
        fn = root.body[0]
        original = ast.parse(module.source).body[0]
        if (not isinstance(fn, ast.FunctionDef) or fn.name != module.name
                or fn.decorator_list or fn.returns or getattr(fn, 'type_params', ())
                or ast.dump(fn.args) != ast.dump(original.args)):
            return None
        return ast.unparse(fn)
    except (ValueError, SyntaxError, RecursionError):
        return None


def measure(name, src, checks, missing):
    if not src:
        return dict(status=missing, passed=0, total=len(checks))
    outcomes = restricted(name, src, checks)
    passed = outcomes.count('pass')
    status = next((item for item in outcomes if item != 'pass'), 'pass')
    return dict(status=status, passed=passed, total=len(checks))


def grade(name, files, *, held=False):
    """Only after manual review of the two synthetic function edits."""
    job, modules, (params, expression), checks = bank(held)[name]
    if files.keys() != job['files'].keys() or files['caller.py'] != job['files']['caller.py']:
        raise ValueError('Unexpected file set or changed caller')
    functions = [source(m, files[k+'.py']) for m, k in zip(modules, PARTS[:2], strict=True)]
    results = [measure(m.name, src, group, 'format')
               for m, src, group in zip(modules, functions, checks[:2], strict=True)]
    combined = None
    if all(functions):
        nested = indent('\n'.join(functions), '    ')
        combined = f'def process({params}):\n{nested}\n    return {expression}'
    results.append(measure('process', combined, checks[-1], 'incomplete'))
    return dict(solved=all(r['status'] == 'pass' for r in results),
                **dict(zip(PARTS, results, strict=True)))
