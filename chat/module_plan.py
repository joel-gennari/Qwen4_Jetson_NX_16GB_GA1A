"""Check reviewed module dependencies and results without reading or running a project."""
from copy import deepcopy
from graphlib import CycleError, TopologicalSorter
from pathlib import PurePosixPath
import re


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _graph(plan, text):
    """Return the direct dependencies in declaration order after checking the entire record."""
    def label(value):
        _require(isinstance(value, str) and value.strip(), 'Expected nonempty plan text.')
        if text is not None:
            text(value)

    def labels(items, allow_empty=False):
        _require(isinstance(items, list) and (items or allow_empty), 'Expected a plan list.')
        for item in items:
            label(item)
        _require(len(set(items)) == len(items), 'Duplicate plan entry.')

    _require(isinstance(plan, dict) and plan.keys() == {'baseline', 'steps', 'integration', 'results'},
             'Expected baseline, steps, integration and results.')
    labels(plan['baseline'])
    labels(plan['integration'])
    steps = plan['steps']
    _require(isinstance(steps, list) and steps, 'Expected at least one module step.')
    needs = {'baseline': []}
    checks = {'baseline': plan['baseline'], 'integration': plan['integration']}
    for step in steps:
        _require(isinstance(step, dict) and
                 step.keys() == {'id', 'work', 'workflow', 'files', 'needs', 'checks'},
                 'Invalid module step.')
        stage = step['id']
        label(stage)
        _require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', stage) and stage not in checks,
                 'Use distinct short step IDs other than baseline and integration.')
        label(step['work'])
        label(step['workflow'])
        labels(step['files'])
        for name in step['files']:
            path = PurePosixPath(name)
            _require(path.parts and not path.is_absolute() and name == str(path)
                     and '..' not in path.parts and '.git' not in path.parts
                     and '\\' not in name and not re.match('[A-Za-z]:', name)
                     and not any(ord(c) < 32 for c in name),
                     'Use relative project file paths.')
        labels(step['checks'])
        labels(step['needs'], allow_empty=True)
        checks[stage] = step['checks']
        needs[stage] = step['needs'] or ['baseline']

    ids = [step['id'] for step in steps]
    allowed = set(ids)
    _require(all(allowed.issuperset(s['needs']) for s in steps),
             'Dependencies must refer to module steps.')
    needs['integration'] = ids
    try:
        TopologicalSorter(needs).prepare()
    except CycleError:
        raise ValueError('Cyclic module dependencies.') from None

    results = plan['results']
    _require(isinstance(results, dict) and results.keys() <= needs.keys(), 'Unknown plan result.')
    for stage, result in results.items():
        _require(isinstance(result, dict) and result.keys() == {'status', 'evidence'}
                 and result['status'] in ('passed', 'blocked', 'failed'), 'Invalid stage result.')
        evidence = result['evidence']
        _require(isinstance(evidence, dict) and evidence and evidence.keys() <= set(checks[stage]),
                 'Supply reviewed evidence for a declared check.')
        for value in evidence.values():
            label(value)
        if result['status'] == 'passed':
            _require(len(evidence) == len(checks[stage]), 'Every check needs passing evidence.')
    passed = {stage for stage, result in results.items() if result['status'] == 'passed'}
    _require(all(passed.issuperset(needs[stage]) for stage in results),
             'A prerequisite has not passed.')
    return needs


def validate(plan, text):
    """Validate explicit records using the checkpoint's privacy checks on free text."""
    _graph(plan, text)


def describe(plan):
    """List the available steps in plan order. Blocked stages need an explicit review."""
    needs = _graph(plan, None)
    results = plan['results']
    ready, waiting, blocked = [], {}, []
    for stage, dependencies in needs.items():
        if stage in results:
            if results[stage]['status'] != 'passed':
                blocked.append(stage)
            continue
        missing = [dep for dep in dependencies if results.get(dep, {}).get('status') != 'passed']
        if missing:
            waiting[stage] = missing
        else:
            ready.append(stage)
    return dict(ready=ready, waiting=waiting, blocked=blocked,
                complete=results.get('integration', {}).get('status') == 'passed')


def apply(plan, stage, result, text):
    """Record a reviewed outcome, or reopen with None and invalidate dependent evidence."""
    needs = _graph(plan, text)
    _require(isinstance(stage, str) and stage in needs, 'Unknown plan stage.')
    results = plan['results'].copy()
    if result is None:
        _require(stage in results, 'Only a recorded stage can be reopened.')
        invalid = {stage}
        for name in TopologicalSorter(needs).static_order():
            if not invalid.isdisjoint(needs[name]):
                invalid.add(name)
        for name in invalid:
            results.pop(name, None)
    else:
        _require(results.get(stage, {}).get('status') != 'passed',
                 'Reopen a passed stage before changing it.')
        results[stage] = result
    updated = dict(plan, results=results)
    validate(updated, text)
    return deepcopy(updated)
