"""Pair one original and one independent creation task per server load."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.path.append(str(Path(__file__).resolve().parents[1]/'round11'))
import compare

# Order reverses between pairs. Both builds see identical server reloads.
PAIRS = [('stock', 'calendar'), ('tiles', 'runsort'), ('sphere', 'quota')]
ORDER = [(arm, pair) for arms, pair in zip(('AB','BA','AB'), PAIRS) for arm in arms]
JOBS = {
    'calendar': 'Create a calendar library. Implement free_slots(busy, start, end, minimum) for unsorted pairs of integer minute offsets. Return maximal free half-open intervals within [start, end) at least minimum minutes long in sorted order. Clip overlapping busy times. Reject reversed intervals and nonpositive minimum. Do not mutate input.',
    'runsort': 'Create a library to merge sorted iterables. Implement merge_unique(streams) as a lazy generator of increasing integers from sorted iterators with duplicates. Support empty and infinite inputs and detect a decreasing value within a stream with ValueError. Use O(number of streams) extra memory.',
    'quota': 'Create a library to implement per-user quotas. Implement allowed(events, limit, window) returning a boolean per (timestamp, user) pair. Count only accepted events in the trailing window, excluding its lower endpoint. Enforce global nondecreasing time and positive limit and window. Do not mutate input.',
}
CHECKS = {
    'calendar': ('What is the Python value of list(range(7, -2, -3))? Return only a JSON array.', [7,4,1]),
    'runsort': ('What is the Python value of sorted(set([2, 9, 2, 6]) - {9})? Return only a JSON array.', [2,6]),
    'quota': ('What is the Python value of [i for i in range(8) if i % 3 == 2]? Return only a JSON array.', [2,5]),
}
EDIT = ('rename_key', 'def key(row):\n    return row["name"]\n',
        'In key, return row["name"].casefold() instead of the original value.',
        'def key(row):\n    return row["name"].casefold()\n')


def extra(key):
    from check_routes import edit_case
    suffix = ' Give a single Python code block with type hints, a docstring and six unittest cases including edge cases. Standard library only. No explanation.'
    yield (key, JOBS[key]+suffix, 1536, None), None
    prompt, truth = CHECKS[key]
    yield ('check_'+key, prompt, 64, truth), None
    if key == 'calendar':
        yield edit_case(*EDIT)


def diagnostic(row, answer):
    """Describe the existing score with fixed labels only. Never return text or parser messages."""
    if row['finish'] == 'length':
        return 'truncated'
    if row['finish'] != 'stop':
        return 'unexpected_stop'
    if 'syntax' not in row and 'reference_ast' not in row:
        def reject_constant(_):
            raise ValueError('Non-JSON numeric constant')
        try:
            value = json.loads(answer, parse_constant=reject_constant)
        except (ValueError, RecursionError):
            return 'malformed_json'
        if not isinstance(value, list):
            return 'wrong_json_type'
        return 'correct_json' if row['correct'] else 'wrong_json_value'
    if row.get('syntax') or row.get('reference_ast'):
        return 'parsed' if 'syntax' in row else 'matched_edit'
    # Mirror coding.syntax and edits.match_code. The original score remains authoritative.
    match = re.search(r'```(?:python|py)?\s*\n(.*?)```', answer, re.S)
    code = (match.group(1) if match else answer).strip()
    if not code or (not match and ('```' in answer or '~~~' in answer)):
        return 'extraction_failed'
    try:
        ast.parse(code)
    except SyntaxError:
        return 'fenced_syntax_error' if match else 'plain_parse_error'
    return 'edit_mismatch' if 'reference_ast' in row else 'missing_top_level_function'


def measure(log, pair):
    from bench import generate
    from edits import match_code
    from coding import syntax
    original, fresh = pair
    compare.benchmark(log, [original])
    for task, expected in extra(fresh):
        start = log.stat().st_size
        row = generate(18094, task, 0)
        with log.open('rb') as f:
            f.seek(start)
            routes = [line.split(b'qwen4_route=')[1].split()[0].decode()
                      for line in f if b'qwen4_route=' in line]
        answer = row.pop('answer')
        row['sha256'] = sha256(answer.encode()).hexdigest()
        row['route'] = 'edits' if expected else 'coding'
        if expected:
            row['reference_ast'] = match_code(answer, expected)
        if task[0] == fresh:
            row['syntax'] = syntax(answer)
        row['diagnostic'] = diagnostic(row, answer)
        if routes != [row['route']] or row['timings']['cache_n']:
            raise ValueError('Route or cache mismatch')
        print(json.dumps(row), flush=True)


if __name__ == '__main__':
    compare.trial(Path(sys.argv[1]).resolve(), int(sys.argv[2]), schedule=ORDER, measure=measure)
