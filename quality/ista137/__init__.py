"""Frozen caller feedback and disjoint hidden grades for reviewed synthetic projects."""
from copy import deepcopy
from functools import lru_cache
import json
from pathlib import Path
from textwrap import indent

from quality.grade import grade as restricted
from quality.ista135 import PARTS
from quality.ista135.projects import digest
from quality.ista136 import _extract, _grade
from quality.ista136.fixture import build
from .projects import CASES, INVALID, VISIBLE


def package(case, index):
    job = build(case, invalid_row=INVALID[index])
    roots = ('src', 'jobs', 'apps')
    modules = (('normalize','planner','api'), ('events','pricing','service'), ('ingest','scoring','engine'))
    paths = dict(zip(('ingest','policy','service'),modules[index%3],strict=True))
    docs = 'spec/'+case.name+'.md'
    def rename(path):
        if path.startswith('docs/'):
            return docs
        name = path.split('/')[-1][:-3]
        return f'{roots[index%3]}/{case.name}/{paths.get(name,name)}.py'
    files = {}
    for path,src in job['files'].items():
        for old,new in paths.items():
            src = src.replace('from .'+old+' import','from .'+new+' import')
        files[rename(path)] = src
    prompt = job['prompt']
    for old in job['targets']:
        prompt = prompt.replace(old,rename(old))
    caller,*other = map(rename,job['context'])
    n = index%3
    context = [caller,*other[n:],*other[:n]]
    prompt = prompt.replace(', '.join(job['context']),', '.join(context))
    return dict(job,files=files,targets=list(map(rename,job['targets'])),context=context,prompt=prompt)


@lru_cache(maxsize=2)
def _bank(held):
    bank = {}
    for i,case in enumerate(CASES):
        if (i>=4) != held:
            continue
        visible = [([rows,k],case.second.fn(case.first.fn(rows),k)) for rows,k in VISIBLE[case.name]]
        exclude = {digest(args[0]) for args,_ in visible} | {digest(case.example[0])}
        first,second,caller = case.checks()
        def independent(group):
            return [(args,v) for args,v in group if digest(args[0]) not in exclude]
        checks = (independent(first),second,independent(caller))
        bank[case.name] = (case,package(case,i),checks,visible)
    return bank


def freeze(held=False):
    bank = _bank(held)
    return dict(tasks=digest([job for _,job,_,_ in bank.values()]),
                checks=digest({name:data[2] for name,data in bank.items()}),
                visible=digest({name:data[3] for name,data in bank.items()}))


def verified(held=False):
    path = Path(__file__).with_name('held.json' if held else 'freeze.json')
    if freeze(held) != json.loads(path.read_text()):
        raise ValueError('Round 137 fixture or checks changed')
    return _bank(held)


def tasks(held=False):
    return [deepcopy(data[1]) for data in verified(held).values()]


def counts(held=False):
    return {name:dict(zip(PARTS,map(len,data[2]),strict=True)) for name,data in verified(held).items()}


def grade(name, files, held=False):
    return _grade(verified(held)[name][:3],files)


def verify(name, files, held=False):
    """Check only the six visible calls in one sandbox. Review both synthetic edits first."""
    case,job,_,visible = verified(held)[name]
    original = job['files']
    def failed():
        return dict(passed=0,total=len(visible),feedback='Check both function signatures and edit scope.')
    if files.keys()!=original.keys() or any(files[p]!=original[p] for p in original if p not in job['targets']):
        return failed()
    functions = []
    for module,path in zip((case.first,case.second),job['targets'],strict=True):
        text,_ = _extract(module,original[path],files[path])
        if not text:
            return failed()
        functions.append(text)
    caller = original[job['context'][0]].split('def process(',1)[1].split('\n\n',1)[0]
    signature,expression = caller.split('\n',1)
    source = 'def process('+signature+'\n'+indent('\n'.join(functions),'    ')+'\n'+expression

    # The restricted grader only returns pass/fail statuses. Recover ordinary small integer
    # answers by bounded equality checks on the same six inputs, with no extra worker privileges.
    values = range(-16,65)
    probes = [(args,value) for args,_ in visible for value in values]
    outcomes = restricted('process',source,visible+probes)
    results = outcomes[:len(visible)]
    feedback = ''
    for i,((args,expected),status) in enumerate(zip(visible,results,strict=True)):
        if status=='pass':
            continue
        start = len(visible)+i*len(values)
        matches = outcomes[start:start+len(values)]
        if status=='wrong' and matches.count('pass')==1:
            actual = values[matches.index('pass')]
            feedback = f'process({args[0]!r}, {args[1]}) expected {expected}, got {actual}.'
        elif status=='wrong':
            feedback = f'process({args[0]!r}, {args[1]}) expected {expected}, got a different result.'
        elif status=='mutated':
            feedback = 'The caller input changed. Preserve all input values.'
        else:
            feedback = 'Caller verification could not complete. Use self-contained basic Python operations.'
        break
    return dict(passed=results.count('pass'),total=len(visible),feedback=feedback)
