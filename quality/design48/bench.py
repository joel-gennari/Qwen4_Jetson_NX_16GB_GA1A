"""Build synthetic prompt-only bundles. Grade locally without running generated code."""
import csv
import hashlib
import json
from pathlib import Path
import sys

from quality.adaptive47.prepare import stage
from .cases import CASES, grade
from chat.specialists import select

RELEASED = json.loads(Path(__file__).with_name("released.json").read_text())

GENERAL = ('Review the requirements before responding. Check your proposed answer for errors, '
           'missing constraints and unsupported assumptions. Return only the requested result.')
SHORT = {
    'design-critique': 'Trace the user action. Check state, hierarchy and keyboard access against supplied evidence. Distinguish a real blocker from a preference. If the evidence shows no issue, do not invent one.',
    'frontend': 'Preserve existing hooks and behaviour. Use semantic HTML and accessible names. Check focus, long text and narrow layouts. Inspect the final markup and selectors against every constraint.',
    'ux-writing': 'Name the true state and the available action in plain language. Preserve required terms, placeholders and facts exactly. Check the final string against all length and punctuation limits.',
}


def jobs(split):
    items = []
    for case in CASES:
        if case['split'] != split:
            continue
        text, skill = case['question'], case['skill']
        profile = RELEASED['profiles'][skill]
        arms = [('direct', ''), ('general', GENERAL), ('released', profile),
                ('compact', SHORT[skill]+' Follow the requested output format exactly.')]
        offset = len(items) % len(arms)
        requests = [[name, text+('\n\n'+extra if extra else ''), 512]
                    for name, extra in arms[offset:]+arms[:offset]]
        items.append(dict(id=case['id'], requests=requests))
    return items


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def checked(root, expected):
    if (root/'exit').read_text().strip() != '0':
        raise ValueError('Run incomplete')
    with (root/'guard.csv').open() as stream:
        guards = list(csv.DictReader(stream))
    guard = dict(max_C=max(float(x['max_C']) for x in guards),
                 min_MiB=min(int(x['available_MiB']) for x in guards), samples=len(guards))
    if guard['max_C'] >= 75 or guard['min_MiB'] < 1200:
        raise ValueError('Guard limit')
    rows, answers = [[json.loads(s) for s in (root/name).read_text().splitlines()]
                     for name in ('rows.jsonl', 'answers.private')]
    flat = [(j['id'], *r) for j in expected for r in j['requests']]
    if not len(flat) == len(rows) == len(answers):
        raise ValueError('Missing results')
    for (key, arm, prompt, budget), row, answer in zip(flat, rows, answers):
        if ((row['id'],row['arm'],row['budget']) != (key,arm,budget) or
                row['prompt_sha256'] != digest(prompt) or row['answer_sha256'] != digest(answer)
                or row['route'] != 'coding' or not row['thought'] or row['cache_n']):
            raise ValueError('Unexpected result')
    return guard, rows, answers


def report(root, split):
    guard, rows, answers = checked(root, jobs(split))
    cases = {c['id']:c for c in CASES}
    for row, text in zip(rows, answers):
        case = cases[row['id']]
        row.update(skill=case['skill'], failures=grade(case, text))
        row['passed'] = not row['failures'] and row['finish']=='stop'
        row['initial_route'] = RELEASED['routes'][case['id']]
        row['route_after'] = (select(case['question']) or {}).get('key','direct')
    return dict(guard=guard, rows=rows)


if __name__ == '__main__':
    op, split, path = sys.argv[1:]
    if op == 'prepare':
        stage(Path(path), jobs(split))
    elif op == 'report':
        print(json.dumps(report(Path(path), split), indent=2))
    else:
        raise ValueError(op)
