"""Static comparison only. No reply is imported, run or written to the report."""
import argparse
import ast
import hashlib
import io
import json
from pathlib import Path
import re
import tokenize

OUT = Path('results/2026-12-13/lab-36')
RUN = OUT.parent / 'lab-34/run.json'


def body(text):
    fence = re.fullmatch(r'\s*```(?:python|py)?\s*\n(.*?)```\s*', text, re.S)
    source = (fence.group(1) if fence else text).strip()
    function, = ast.parse(source).body
    if not isinstance(function, ast.FunctionDef):
        raise ValueError('Expected a function')
    first = function.body[int(ast.get_docstring(function) is not None)]
    lines = source.splitlines()
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.COMMENT:
            row, col = token.start
            lines[row - 1] = lines[row - 1][:col]
    # Preserve indentation and ignore trailing spaces.
    return [line.rstrip() for line in lines[first.lineno-1:] if line.strip()]


def overlap(a, b):
    prefix = 0
    while prefix < min(len(a), len(b)) and a[prefix] == b[prefix]:
        prefix += 1
    # Longest common subsequence, counting each line at most once.
    counts = [0] * (len(b) + 1)
    for left in a:
        previous = counts
        counts = [0]
        for i, right in enumerate(b):
            counts.append(previous[i] + 1 if left == right else max(counts[-1], previous[i+1]))
    return dict(lines=len(b), prefix=prefix, in_order=counts[-1])


def compare(rows, answers):
    by_task = {}
    for r, text in zip(rows, answers, strict=True):
        digest = hashlib.sha256(text.encode()).hexdigest()
        if r['answer_sha256'] != digest or set(r['checks']) != {'pass'}:
            raise ValueError('Reply differs or failed grading')
        by_task.setdefault(r['name'], {})[r['arm']] = (r, text)
    results = {}
    for name, group in by_task.items():
        accepted, proposal = group['accept']
        original = body(proposal)
        result = dict(draft_lines=len(original))
        for arm in ('restart', 'salvage'):
            trial, answer = group[arm]
            if trial['reference_sha256'] != accepted['answer_sha256'] or trial['option'] == accepted['option']:
                raise ValueError('Unmatched proposal or correction')
            result[arm] = overlap(original, body(answer))
        results[name] = result
    return results


def totals(rows, comparisons):
    report = {}
    for arm in ('restart', 'salvage'):
        trials = [r for r in rows if r['arm'] == arm]
        if sorted(r['name'] for r in trials) != sorted(comparisons):
            raise ValueError('Missing task')
        report[arm] = dict(
            wait_s=round(sum(r['wait_s'] for r in trials), 4),
            tokens=sum(r['completed'][-1]['tokens'] for r in trials),
            **{field: sum(c[arm][field] for c in comparisons.values())
               for field in ('lines', 'prefix', 'in_order')})
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--answers', type=Path, help='Reviewed synthetic answers.private file')
    args = parser.parse_args()
    rows = json.loads(RUN.read_text())['rows']
    if args.answers:
        comparisons = compare(rows, map(json.loads, args.answers.read_text().splitlines()))
    else:
        comparisons = json.loads((OUT/'overlap.json').read_text())['tasks']
    print(json.dumps(dict(tasks=comparisons, totals=totals(rows, comparisons)), indent=2))
