"""Only for manually reviewed synthetic answers, using the restricted worker."""
import argparse
import ast
import json
from pathlib import Path
import re
import textwrap
import time

from quality.grade import grade
from quality.repair18.run import digest
from quality.repair18.score import source
from quality.round19 import prepare as p
from quality.round19.run import body


def definitions(answer, functions):
    block = re.fullmatch(r'\s*' + p.FENCE + r'(?:python|py)?\s*\n(.*?)' + p.FENCE + r'\s*', answer, re.S)
    try:
        nodes = ast.parse((block[1] if block else answer).strip()).body
    except (SyntaxError, ValueError, RecursionError):
        return [None]*len(functions)
    if len(nodes) != len(functions):
        return [None]*len(functions)
    result = []
    for node, (name, params, *_) in zip(nodes, functions):
        expected = ast.parse(f'def {name}({params}): pass').body[0]
        ok = (isinstance(node, ast.FunctionDef) and node.name == name and not node.decorator_list
              and not node.returns and ast.dump(node.args) == ast.dump(expected.args)
              and not any(isinstance(x, (ast.Lambda, ast.NamedExpr, ast.Import, ast.ImportFrom))
                          for x in ast.walk(node)))
        result.append(ast.unparse(node) if ok else None)
    return result


def test(name, src, cases, missing='format'):
    if not src:
        return dict(status=missing, checks=[])
    checks = grade(name, src, cases)
    if set(checks) == {'pass'}:
        status = 'pass'
    elif checks[0] in ('unsupported', 'signature', 'parse', 'timeout', 'resource-limit'):
        status = checks[0]
    else:
        status = 'wrong'
    return dict(status=status, checks=checks)


def pipeline(task, sources):
    params, expr, examples, hidden = task[4]
    if not all(sources):
        return dict(status='incomplete', checks=[])
    nested = textwrap.indent('\n'.join(sources), '    ')
    src = f'def process({params}):\n{nested}\n    return {expr}'
    return test('process', src, examples + hidden)


def verify(jobs, rows):
    if len(rows) != len(jobs):
        raise ValueError('Incomplete bank')
    for job, r in zip(jobs, rows):
        limit = body(job['text'], job['arm'])['max_tokens']
        if not (all(r[k] == job[k] for k in ('name', 'part', 'arm'))
                and r['prompt_sha256'] == digest(job['text']) and r['limit'] == limit
                and r['route'] == 'edits' and not r['cached'] and not r['observed']
                and 0 < r['wall_s'] <= 90 and 0 <= r['tokens'] <= limit
                and r['finish'] in ('stop', 'length')):
            raise ValueError('Request mismatch')


def assess(label, task, row, answer):
    if row['answer_sha256'] != digest(answer):
        raise ValueError('Reply mismatch')
    start = time.monotonic()
    multi = label.startswith('projects')
    full = row['arm'] in ('patch', 'repeat')
    fns = task[2:4] if full else [task[2+row['part']] if multi else task]
    cutoff = row['finish'] == 'length'
    if cutoff:
        sources = [None]*len(fns)
    elif row['arm'] in ('plain', 'examples'):
        sources = [source(*task[:2], answer)]
    else:
        sources = definitions(answer, fns)
    results = [test(fn[0], src, fn[4]+fn[5], 'cutoff' if cutoff else 'format')
               for fn, src in zip(fns, sources)]
    if full:
        results.append(pipeline(task, sources))
    return dict(**row, results=results, grade_s=round(time.monotonic()-start, 5)), sources


def combine(task, first, sources, replacements):
    start = time.monotonic()
    parts = list(first['results'][:2])
    for r, candidate in replacements:
        part = r['part']
        parts[part] = r['results'][0]
        sources[part] = candidate[0]
    parts.append(pipeline(task, sources))
    return dict(name=task[0], results=parts, grade_s=round(time.monotonic()-start, 5))


def save(path, records):
    with path.open('x') as output:
        for record in records:
            print(json.dumps(record), file=output)


def evaluate(label, stage, reviewed, originals=None):
    tasks = {t[0]: t for t in p.bank(label)}
    folder = p.ROOT/label
    probe, *rows = p.read(reviewed/'rows.jsonl')
    if probe['context'] != 32768 or not probe['distinct_controls'] or probe['presence_penalty'] != 1.5:
        raise ValueError('Unexpected server settings')
    verify(p.jobs(label, stage), rows)
    answers = p.read(reviewed/'answers.private')
    if len(rows) != len(answers):
        raise ValueError('Missing replies')
    pairs = [assess(label, tasks[r['name']], r, a) for r, a in zip(rows, answers)]
    folder.mkdir(exist_ok=True, parents=True)
    if stage == 'next' and label.startswith('projects'):
        prior = p.read(folder/'first.jsonl')
        verify(p.jobs(label, 'first'), prior)
        raw = p.read(originals/'answers.private')
        if len(prior) != len(raw):
            raise ValueError('Missing first attempts')
        combined = []
        for r, a in zip(prior, raw):
            task = tasks[r['name']]
            if r['answer_sha256'] != digest(a):
                raise ValueError('Mismatched first answer')
            retries = [(x, s) for x, s in pairs if x['name'] == task[0] and x['arm'] == 'rewrite']
            if retries:
                src = definitions(a, task[2:4]) if r['finish'] == 'stop' else [None, None]
                combined.append(combine(task, r, src, retries))
        save(folder/'combined.jsonl', combined)
    save(folder/(stage+'.jsonl'), [r for r, _ in pairs])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('label', choices=p.BANKS)
    parser.add_argument('stage', choices=['first', 'next'])
    parser.add_argument('--reviewed', type=Path, required=True)
    parser.add_argument('--originals', type=Path)
    evaluate(**vars(parser.parse_args()))
