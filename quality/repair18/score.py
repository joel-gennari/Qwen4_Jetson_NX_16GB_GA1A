"""Grade only reviewed synthetic replies, then replay decisions from the public records."""
import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import re
import time

from quality.grade import grade
from quality.repair18 import prompts, rewrite
from quality.repair18.run import digest


def source(name, params, answer):
    fence = re.fullmatch(r'\s*' + chr(96)*3 + r'(?:python|py)?\s*\n(.*?)' + chr(96)*3 + r'\s*', answer, re.S)
    body = (fence[1] if fence else answer).strip()
    if not body.startswith('return'):
        return None
    src = f'def {name}({params}):\n    {body}'
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError, RecursionError):
        return None
    statements = tree.body[0].body
    if (len(tree.body) != 1 or len(statements) != 1 or not isinstance(statements[0], ast.Return)
            or statements[0].value is None or any(isinstance(x, (ast.Lambda, ast.NamedExpr))
                                                  for x in ast.walk(tree))):
        return None
    return src


def evaluate(task, row, answer):
    name, params, _, _, visible, hidden = task
    if digest(answer) != row['answer_sha256']:
        raise ValueError('Unmatched answer')
    start = time.monotonic()
    src = source(name, params, answer)
    status = 'cutoff' if row['finish'] == 'length' else 'format'
    outcomes = []
    if src and status != 'cutoff':
        outcomes = grade(name, src, visible + hidden)
        if outcomes[0] in ('parse', 'signature', 'unsupported', 'timeout', 'resource-limit'):
            status = outcomes[0]
        else:
            status = 'pass' if set(outcomes) == {'pass'} else 'wrong'
    return dict(**row, status=status, checks=outcomes, grade_s=round(time.monotonic()-start, 5))


def verified(tasks, rows, protocol=prompts):
    jobs = list(protocol.requests(tasks))
    if len(rows) != len(jobs):
        raise ValueError('Incomplete bank')
    for row, job in zip(rows, jobs):
        if not (job['name'] == row['name'] and job['arm'] == row['arm']
                and row['prompt_sha256'] == digest(job['text']) and row['route'] == 'edits'
                and not row['observed'] and row['cached'] == 0 and row['finish'] in ('stop', 'length')
                and 0 < row['wall_s'] <= 90 and 0 <= row['tokens'] <= 128):
            raise ValueError('Invalid request record')


def visible_pass(row):
    return row['checks'][:2] == ['pass', 'pass']


def summary(rows):
    records = {(r['name'], r['arm']): r for r in rows}
    names = sorted({r['name'] for r in rows})
    plain = [records[n, 'plain'] for n in names]
    examples = [records[n, 'examples'] for n in names]
    retry = [b for a, b in zip(plain, examples) if not visible_pass(a)]
    selected = [a if visible_pass(a) or not visible_pass(b) else b for a, b in zip(plain, examples)]
    base = {a['name'] for a in plain if a['status'] == 'pass'}
    report = {}
    for method, final, calls in [('plain', plain, plain), ('examples', examples, examples),
                                 ('retry', selected, plain + retry)]:
        solved = {r['name'] for r in final if r['status'] == 'pass'}
        wall = sum(r['wall_s'] for r in calls)
        grading = sum(r['grade_s'] for r in calls)
        report[method] = dict(
            solves=len(solved), gains=sorted(solved-base), losses=sorted(base-solved),
            requests=len(calls), final_status=dict(Counter(r['status'] for r in final)),
            false_pass=[r['name'] for r in final if visible_pass(r) and r['status'] != 'pass'],
            cutoffs=sum(r['finish'] == 'length' for r in calls),
            request_s=round(wall, 4), grade_s=round(grading, 5),
            tokens=sum(r['tokens'] for r in calls),
            solves_per_request_hour=round(3600*len(solved)/wall, 2),
            solves_per_hour_with_grading=round(3600*len(solved)/(wall+grading), 2))
    return report


def qualifies(report, method):
    a, b = report['plain'], report[method]
    if method == 'examples':
        cost = all(b[k] > a[k] for k in ('solves_per_request_hour', 'solves_per_hour_with_grading'))
    elif method == 'retry':
        cost = (b['request_s'] <= 2*a['request_s'] and
                b['request_s']+b['grade_s'] <= 2*(a['request_s']+a['grade_s']))
    else:
        raise ValueError('Unknown method')
    return cost and len(b['gains']) >= 2 and not b['losses'] and b['cutoffs'] <= a['cutoffs']


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('label')
    parser.add_argument('directory', type=Path)
    parser.add_argument('--reviewed', type=Path, help='Private directory of manually reviewed synthetic replies')
    args = parser.parse_args()
    protocol = prompts if args.label == 'development' else rewrite
    tasks = protocol.bank(args.label)
    path = args.directory / 'grades.jsonl'
    if args.reviewed:
        probe, *rows = map(json.loads, (args.reviewed/'rows.jsonl').read_text().splitlines())
        if probe['context'] != 32768 or probe['presence_penalty'] != 1.5 or not probe['distinct_controls']:
            raise ValueError('Unexpected profile')
        verified(tasks, rows, protocol)
        answers = list(map(json.loads, (args.reviewed/'answers.private').read_text().splitlines()))
        if len(answers) != len(rows):
            raise ValueError('Incomplete answers')
        by_name = {t[0]: t for t in tasks}
        grades = [evaluate(by_name[r['name']], r, a) for r, a in zip(rows, answers)]
        args.directory.mkdir(parents=True, exist_ok=True)
        with path.open('x') as output:
            for result in grades:
                print(json.dumps(result), file=output)
    rows = list(map(json.loads, path.read_text().splitlines()))
    verified(tasks, rows, protocol)
    print(json.dumps(summary(rows), indent=2))


if __name__ == '__main__':
    main()
