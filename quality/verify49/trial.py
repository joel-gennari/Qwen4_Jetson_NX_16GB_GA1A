"""Build prompts locally and check complete private batches before scoring."""
import json
from pathlib import Path
import shutil
import sys

from quality.adaptive47.prepare import manifest, stage
from quality.design48.bench import digest
from quality.design48.collect import guard
from .bank import CASES, grade
from .prompts import CODES, selector, focused, verify

BASELINE = json.loads(Path(__file__).with_name('baseline.json').read_text())


def decisions():
    return [dict(id=c['id'], requests=[[str(i), selector(c['question'], i), 12]
                                       for i in ((0, 1) if n % 2 else (1, 0))])
            for n, c in enumerate(CASES)]


def prepare(root, jobs):
    stage(root, jobs)
    shutil.copyfile(Path(__file__).with_name('client.py'), root/'client.py')
    manifest(root)


def read(root, jobs):
    limits = guard(root)
    rows, answers = [[json.loads(line) for line in (root/name).read_text().splitlines()]
                     for name in ('rows.jsonl', 'answers.private')]
    refs = [(job['id'], a, digest(t), size) for job in jobs for a, t, size in job['requests']]
    if len(rows) != len(refs) or len(rows) != len(answers):
        raise ValueError('Missing observations')
    pairs = {}
    for ref, r, answer in zip(refs, rows, answers):
        key = r['id'], r['arm']
        if ((*key, r['prompt_sha256'], r['limit']) != ref or key in pairs
                or digest(answer) != r['answer_sha256'] or r['route'] != 'coding'
                or r['thought'] != (r['limit'] != 12) or r['cache_n']
                or r['predicted_n'] > r['limit']):
            raise ValueError('Unexpected telemetry')
        pairs[key] = r, answer
    return dict(guard=limits, rows=rows), pairs


def decisions_report(root):
    data, pairs = read(root/'choose', decisions())
    for row, answer in pairs.values():
        label = answer.strip() if row['finish'] == 'stop' else ''
        row['label'] = CODES.get(label, 'invalid')
    return data


def choices(data, case):
    a, b = [next(r['label'] for r in data['rows'] if r['id'] == case['id'] and r['arm'] == arm)
            for arm in ('0', '1')]
    return a if a == b and a != 'invalid' else 'general'


def branches(data, case):
    local = BASELINE['local'][case['id']]
    model = choices(data, case)
    ordinary = BASELINE['guidance']
    variants = dict(direct='', local=ordinary.get(local, ''), model=ordinary.get(model, ''),
                    local_focus=focused(local), adaptive=focused(model), assigned=focused(case['skill']))
    return {arm: case['question'] + ('\n\n' + extra if extra else '') for arm, extra in variants.items()}


def solvers(data, cases):
    jobs = []
    for i, case in enumerate(cases):
        unique = list(dict.fromkeys(branches(data, case).values()))
        offset = i % len(unique)
        jobs.append(dict(id=case['id'], requests=[[digest(t)[:12], t, 3048]
                                                  for t in unique[offset:] + unique[:offset]]))
    return jobs


def reviews(data, cases, proposals):
    jobs = []
    for case in cases:
        key = case['id']
        token = digest(branches(data, case)['adaptive'])[:12]
        _, answer = proposals[key, token]
        text = verify(case['question'], answer, choices(data, case))
        jobs.append(dict(id=key, requests=[['review', text, 2560]]))
    return jobs


def report(data, cases, proposals, checks):
    summary = {}
    results = []
    for case in cases:
        key = case['id']
        attempts = {}
        for arm, text in [*branches(data, case).items(), ('review', '')]:
            r, answer = checks[key, 'review'] if arm == 'review' else proposals[key, digest(text)[:12]]
            failures = grade(case, answer) if r['finish'] == 'stop' else ['cutoff']
            attempts[arm] = dict(request=r['arm'], failures=failures)
            summary[arm] = summary.get(arm, 0) + int(not failures)
        results.append(dict(id=key, expected=case['skill'], local=BASELINE['local'][key],
                            selected=choices(data, case), attempts=attempts))
    return dict(summary=summary, results=results)


def main(op, root, split):
    if split == 'choose':
        if op == 'prepare':
            return prepare(root/split, decisions())
        return decisions_report(root)
    data = decisions_report(root)
    cases = [c for c in CASES if c['split'] == split]
    if len(cases) != 8:
        raise ValueError('Invalid bank')
    jobs = solvers(data, cases)
    if op == 'prepare':
        return prepare(root/split, jobs)
    first, pairs = read(root/split, jobs)
    second_jobs = reviews(data, cases, pairs)
    if op == 'verify':
        return prepare(root/(split+'check'), second_jobs)
    second, checks = read(root/(split+'check'), second_jobs)
    return dict(first=first, verification=second, **report(data, cases, pairs, checks))


if __name__ == '__main__':
    result = main(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
    if result is not None:
        print(json.dumps(result, indent=2))
