"""Replay conditional repair outcomes from sanitized measurements."""
import json

from .compare import OUT
from .feedback import examples
from .report import summary


def outcomes(data, before):
    previous = {r['id']:r for r in before if r['arm']=='C'}
    probes = examples()
    tasks = {row['id'] for row in data['rows']}
    if tasks != previous.keys() or tasks != probes.keys():
        raise ValueError('Incomplete screen')
    rows = data['rows']
    result = summary(data)['I']
    fixed, lost, triggered, strict = [], [], [], []
    initial_pass = public_pass = public_total = initial_strict = 0
    for row in rows:
        key = row['id']
        public = row['public']
        source = previous[key]
        n = len(probes[key])
        missed = public['failed']
        if (public['count'] != n or sorted(set(missed)) != missed
                or any(i < 0 or i >= n for i in missed)
                or row['calls'][:2] != source['calls'] or len(row['calls']) != 2+bool(missed)):
            raise ValueError('Inconsistent feedback')
        initial = source['status']=='pass'
        final = row['status']=='pass'
        initial_pass += n-len(missed)
        public_total += n
        if missed:
            triggered.append(key)
            if sum(public['retest'].values())!=n:
                raise ValueError('Missing retest')
            passed = public['retest'].get('pass',0)
        else:
            if row['checks'] != source['checks']:
                raise ValueError('Changed retained answer')
            passed = n
        public_pass += passed
        if initial and not missed:
            initial_strict += 1
        if final and passed == n:
            strict.append(key)
        if initial and not final:
            lost.append(key)
        if not initial and final:
            fixed.append(key)
    return dict(original_checks=result, new_examples=public_total, prior_examples_passed=initial_pass,
                final_examples_passed=public_pass, retries=triggered, gains=fixed, losses=lost,
                prior_combined_solves=initial_strict, final_combined_solves=len(strict),
                combined_failures=sorted(tasks-set(strict)), guard=data['guard'])


def replay():
    previous = [r for file in ('first','second')
                for r in json.loads((OUT/(file+'.json')).read_text())['rows']]
    return outcomes(json.loads((OUT/'feedback.json').read_text()),previous)


if __name__=='__main__':
    print(json.dumps(replay(),indent=2))
