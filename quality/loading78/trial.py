"""Grade a full source-aware menu against an explicit user-selected operation."""
import json
from pathlib import Path
import sys

from quality.calculation51 import calculator
from quality.tools74 import live
from .questions import examples


def request(op, question, arm):
    return question if arm == 'menu' else f'@{op} {question}'


def jobs():
    result = []
    for i, (op, question, _) in enumerate(examples()):
        turns = [[arm, calculator.prompt(request(op, question, arm)), 512]
                 for arm in ('menu', 'selected')]
        result.append(dict(id=str(i), requests=turns[::-1] if i % 2 else turns))
    return result


def outcome(op, question, expected, row, text):
    if row['finish'] != 'stop':
        return 'cutoff'
    if len(text) > 2048:
        return 'invalid_call'
    try:
        call = json.loads(text, object_pairs_hook=calculator.unique,
                          parse_constant=calculator.reject, parse_float=calculator.reject)
    except (RecursionError, ValueError):
        return 'invalid_call'
    if call == {'op': 'skip'}:
        return 'skip'
    if not isinstance(call, dict) or type(call.get('op')) is not str:
        return 'invalid_call'
    if call['op'] != op:
        return 'wrong_operation'
    result = calculator.run(request(op, question, row['arm']), text)
    if result is None:
        return 'invalid_call'
    return 'pass' if result == expected else 'incorrect'


def score(work):
    guard, rows, answers = live.run(work, jobs())
    tasks = list(examples())
    for row, text in zip(rows, answers):
        case = tasks[int(row['id'])]
        row['operation'] = case[0]
        row['outcome'] = outcome(*case, row, text)
    return dict(guard=guard, rows=rows)


if __name__ == '__main__':
    print(json.dumps(score(Path(sys.argv[1])), indent=2))


def replay(work):
    """Post-hoc local regrade only. No device access or model retries."""
    from quality.calculation51 import solve
    from quality.design48.bench import checked
    _, rows, replies = checked(work, jobs())
    cases = list(examples())
    for row, raw in zip(rows, replies):
        op, question, expected = cases[int(row['id'])]
        original = outcome(op, question, expected, row, raw)
        row['outcome'] = original
        row['operation'] = op
        row['replay'] = original
        if original == 'invalid_call':
            try:
                _, call, value = solve.solve(request(op, question, row['arm']),
                                            lambda prompt: raw, explicit=True)
            except ValueError:
                continue
            if call['op'] == op and value == expected:
                row['replay'] = 'pass'
    return rows
