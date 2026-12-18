"""Small visible caller grids on a separate alphabet. No hidden tests sent to the verifier."""
from itertools import product
import json
from pathlib import Path
from textwrap import indent

from quality.grade import grade as restricted
from quality.ista135.projects import digest
from quality.ista136 import _extract
from quality.ista137 import verified


EXTRA = {
    'orchard': ([6,2],[4,0],[6,7]),
    'dispatch': ([0,2],[2,7],[0,5]),
    'antenna': ([2,3],[3,2],[2,-3]),
    'ledger': ([9,2],[5,-2],[9,4]),
    'supplies': ([5,1],[8,1],[5,0]),
    'broadcast': ([7,3],[2,0],[7,2]),
}


def grid(record, alphabet):
    case,_,_,visible = record
    taken = {digest(args[0]) for args,_ in visible} | {digest(case.example[0])}
    cases = list(visible)
    for length in range(1,4):
        for rows in product(alphabet[:3],repeat=length):
            if digest(rows) not in taken:
                values = case.first.fn(rows)
                for k in case.settings:
                    cases.append(([list(rows),k],case.second.fn(values,k)))
    return cases


def bank(challenge=False):
    if challenge:
        from . import challenge as extra
        return extra.verified(),extra.EXTRA
    return verified() | verified(True),EXTRA


def freeze(challenge=False):
    records, alphabet = bank(challenge)
    manifest = {}
    for name,record in records.items():
        examples = grid(record,alphabet[name])
        first,_,caller = record[2]
        forbidden = {digest(args[0]) for args,_ in first+caller}
        if any(digest(args[0]) in forbidden for args,_ in examples):
            raise ValueError('Overlapping caller inputs')
        manifest[name] = dict(total=len(examples),sha256=digest(examples))
    return manifest


def manifest(challenge=False):
    path = 'grid-new.json' if challenge else 'grid.json'
    return json.loads(Path(__file__).with_name(path).read_text())


def diagnostic(source, examples, outcomes):
    if outcomes[0] in ('resource-limit','timeout'):
        # A batch timeout has no case index. Seek a witness without attributing it to row zero.
        for args,expected in examples[6:38]:
            outcome, = restricted('process',source,[(args,expected)])
            if outcome in ('resource-limit','timeout'):
                return (f'process({args[0]!r}, {args[1]}) expected {expected}, but exceeded the '
                        'execution limit. Check that every loop makes progress and terminates.')
        return 'Small caller checks exceeded the execution limit. Check that every loop makes progress.'
    for (args,expected),status in zip(examples,outcomes,strict=True):
        if status=='pass':
            continue
        if status=='mutated':
            return 'The caller input changed. Preserve all input values.'
        if status!='wrong':
            return 'Caller verification could not complete. Use self-contained basic Python operations.'
        values = range(-16,65)
        probes = restricted('process',source,[(args,i) for i in values])
        actual = values[probes.index('pass')] if probes.count('pass')==1 else 'a different result'
        return f'process({args[0]!r}, {args[1]}) expected {expected}, got {actual}.'
    return ''


def verify(name, files, challenge=False):
    records, alphabet = bank(challenge)
    case,job,_,_ = record = records[name]
    examples = grid(record,alphabet[name])
    if manifest(challenge)[name]!=dict(total=len(examples),sha256=digest(examples)):
        raise ValueError('Visible grid changed')
    source = job['files']
    if files.keys()!=source.keys() or any(files[k]!=source[k] for k in files if k not in job['targets']):
        raise ValueError('Unexpected changes')
    functions = []
    for module,key in zip((case.first,case.second),job['targets'],strict=True):
        fn,_ = _extract(module,source[key],files[key])
        if not fn:
            return dict(passed=0,total=len(examples),feedback='Check both function signatures and edit scope.')
        functions.append(fn)
    caller = source[job['context'][0]].split('def process(',1)[1].split('\n\n',1)[0]
    signature,expression = caller.split('\n',1)
    body = 'def process('+signature+'\n'+indent('\n'.join(functions),'    ')+'\n'+expression
    outcomes = restricted('process',body,examples)
    return dict(passed=outcomes.count('pass'),total=len(examples),
                feedback=diagnostic(body,examples,outcomes))


def components(name, files):
    """Observe the upstream list on visible inputs before any downstream transformation."""
    records, alphabet = bank(True)
    case,job,_,_ = record = records[name]
    examples = grid(record,alphabet[name])
    if manifest(True)[name]!=dict(total=len(examples),sha256=digest(examples)):
        raise ValueError('Visible grid changed')
    source = job['files']
    if files.keys()!=source.keys() or any(files[k]!=source[k] for k in files if k not in job['targets']):
        raise ValueError('Unexpected changes')
    first,second = job['targets']
    helper,_ = _extract(case.first,source[first],files[first])
    other,_ = _extract(case.second,source[second],files[second])
    distinct = {digest(rows):rows for (rows,k),expected in examples}
    checks = [([rows],case.first.fn(rows)) for rows in distinct.values()]
    statuses = restricted(case.first.name,helper,checks) if helper else ['unsupported']*len(checks)
    result = verify(name,files,True)
    for (args,expected),status in zip(checks,statuses,strict=True):
        if status!='pass':
            result['feedback'] = (f'{case.first.name}({args[0]!r}) expected {expected!r}, '
                                  'but the intermediate result failed. Check values and order.')
            break
    else:
        if helper and other and result['feedback'].startswith('Caller verification could not complete'):
            caller = source[job['context'][0]].split('def process(',1)[1].split('\n\n',1)[0]
            signature,expression = caller.split('\n',1)
            body = 'def process('+signature+'\n'+indent(helper+'\n'+other,'    ')+'\n'+expression
            statuses2 = restricted('process',body,examples)
            for ((rows,k),expected),status in zip(examples,statuses2,strict=True):
                if status in ('IndexError','TypeError','ValueError','KeyError','ZeroDivisionError'):
                    result['feedback'] = (f'process({rows!r}, {k}) expected {expected}, raised {status}. '
                                          'The first function passed intermediate checks. Trace the second function.')
                    break
    result['passed'] += statuses.count('pass')
    result['total'] += len(checks)
    return result
