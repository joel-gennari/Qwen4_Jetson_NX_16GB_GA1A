"""Replay identical branches once, preserving separate model-selection costs."""
import json
from pathlib import Path
import sys

from chat.specialists import select
from .bench import checked, stage
from .modelcheck import CODES
from .outcomes import BANK, routes
from .selector import manifest


def assignments(picks):
    lookup = {(r['id'], r['arm']): r for r in picks['rows']}
    for key, target, text, expected in BANK:
        local = CODES.get((select(text) or {}).get('key'), 'G')
        labels = dict(direct='G', local=local, reference=target)
        labels.update({a: lookup[key, a]['pick'] for a in ('strict', 'flip')})
        branches = {a: ('picked-' if (key, a) in lookup else 'fixed-') + label.replace('?', 'G')
                    for a, label in labels.items()}
        yield key, target, text, expected, labels, branches


def jobs(picks):
    guidance = {code: '\n\n' + select('/' + skill + ' task')['guidance']
                for skill, code in CODES.items()}
    tasks = []
    for i, (key, _, text, _, _, branches) in enumerate(assignments(picks)):
        arms = sorted(set(branches.values()))
        pivot = i % len(arms)
        requests = [[a, text + guidance.get(a[-1], ''), 512] for a in arms[pivot:] + arms[:pivot]]
        tasks.append(dict(id=key, requests=requests))
    return tasks


def prepare(root, picks):
    stage(root, jobs(picks))
    client = root / 'client.py'
    marker = "body['reasoning_budget_tokens'] = budget"
    source = client.read_text()
    if source.count(marker) != 1:
        raise ValueError('Missing budget')
    client.write_text(source.replace(marker, marker +
        "\n                    body['max_tokens'] = 3060 if arm.startswith('picked-') else 3072"))
    manifest(root)


def report(root, picks):
    limits, rows, answers = checked(root, jobs(picks))
    lookup = {(r['id'], r['arm']): r for r in picks['rows']}
    solvers = {(r['id'], r['arm']): (r, a) for r, a in zip(rows, answers)}
    scores = {}
    for key, target, _, expected, labels, branches in assignments(picks):
        for arm, branch in branches.items():
            row, answer = solvers[key, branch]
            row['passed'] = row['finish'] == 'stop' and answer.strip() == expected
            choice = lookup.get((key, arm), {})
            total = row['predicted_n'] + choice.get('predicted_n', 0)
            if total > 3072:
                raise ValueError('Over budget')
            result = scores.setdefault(arm, dict(routes=0, passed=0, general=0, wall_s=0,
                                                  prompt_n=0, predicted_n=0, misses=[], choices=''))
            result['routes'] += int(labels[arm] == target)
            result['passed'] += int(row['passed'])
            result['general'] += int(target == 'G' and row['passed'])
            result['choices'] += labels[arm]
            if not row['passed']:
                result['misses'].append(key)
            for field in ('wall_s', 'prompt_n', 'predicted_n'):
                result[field] += row[field] + choice.get(field, 0)
    for result in scores.values():
        result['wall_s'] = round(result['wall_s'], 3)
    return dict(summary=scores, guard=limits, rows=rows)


if __name__ == '__main__':
    root = Path(sys.argv[2])
    picks = routes(Path(sys.argv[3]))
    if sys.argv[1] == 'prepare':
        prepare(root, picks)
    else:
        print(json.dumps(report(root, picks), indent=2))
