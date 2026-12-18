"""Independent Round 136 inputs and offline grading of reviewed synthetic patches."""
from copy import deepcopy
from functools import lru_cache
import json
from pathlib import Path
from textwrap import indent

from quality.ista135 import PARTS, measure, source
from quality.ista135.projects import digest
from .projects import CASES
from .fixture import build


@lru_cache(maxsize=2)
def _bank(held):
    cases = CASES[4:] if held else CASES[:4]
    return {case.name:(case,build(case),case.checks()) for case in cases}


def freeze(held=False):
    bank = _bank(held)
    return dict(tasks=digest([job for _,job,_ in bank.values()]),
                checks=digest({name:checks for name,(_,_,checks) in bank.items()}))


def verified(held):
    filename = 'held.json' if held else 'freeze.json'
    if freeze(held) != json.loads(Path(__file__).with_name(filename).read_text()):
        raise ValueError('Unexpected Round 136 inputs or checks')
    return _bank(held)


def tasks(held=False):
    return [deepcopy(job) for _,job,_ in verified(held).values()]


def counts(held=False):
    return {name:dict(zip(PARTS,map(len,checks),strict=True))
            for name,(_,_,checks) in verified(held).items()}


def _extract(module, original, edited):
    before, code, after = original.partition(module.source)
    if not code or not before or not after or module.source in after:
        raise ValueError('Expected one unique target per file')
    if not edited.startswith(before) or not edited.endswith(after):
        return None, 'scope'
    region = edited[len(before):-len(after)]
    return source(module,region), 'format'


def grade(name, files, held=False):
    """Grade reviewed synthetic functions on the restricted worker. Never import an edited module."""
    return _grade(verified(held)[name],files)


def _grade(record, files):
    case,job,checks = record
    original = job['files']
    if (files.keys() != original.keys()
            or any(files[k] != v for k,v in original.items() if k not in job['targets'])):
        raise ValueError('Changed read-only file or file set')
    functions = []
    results = []
    for module,key,group in zip((case.first,case.second),job['targets'],checks[:2],strict=True):
        text, missing = _extract(module, original[key], files[key])
        functions.append(text)
        results.append(measure(module.name, text, group, missing))
    combined = None
    if all(functions):
        # Keep the actual fixed service signature and expression from this project's source.
        caller = original[job['context'][0]].split('def process(',1)[1].split('\n\n',1)[0]
        signature, expression = caller.split('\n',1)
        combined = 'def process('+signature+'\n'+indent('\n'.join(functions),'    ')+'\n'+expression
    results.append(measure('process',combined,checks[2],'incomplete'))
    return dict(solved=all(item['status']=='pass' for item in results),
                **dict(zip(PARTS,results,strict=True)))
