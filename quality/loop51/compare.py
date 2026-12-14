"""Separate the model's direct answer from a strictly parsed calculator call."""
import argparse
from pathlib import Path
import os

from chat.specialists import select
from quality.calculation51 import calculator
from quality.loop51 import batch, policies
from quality.loop51.campaign import private, write


def examples():
    from quality.calculation51.examples import EXAMPLES
    return [(str(i), q, a) for i, (q, _, a) in enumerate(EXAMPLES)]


def challenges():
    from quality.replay50.replay import cases, reference
    return [(str(c['seed']), c['prompt'], reference(c)) for c in cases()]


def request(question, arm):
    if arm == 'automatic':
        choice = select(question, format_hint=True) or {}
        key = choice.get('variant', choice.get('key', 'general'))
        return question + ('\n\n' + choice['guidance'] if choice else ''), key
    key, guidance = policies.route(question)
    if arm == 'tool' and key in ('optimization', 'math', 'exact-text'):
        return calculator.prompt(question), key
    if arm == 'profile' and guidance:
        return question + '\n\n' + guidance, key
    return question, key


def compare(root, questions, arms, budget):
    summary = {}
    for arm in arms:
        tasks = []
        routes = {}
        for name, question, _ in questions:
            text, key = request(question, arm)
            routes[name] = key
            tasks.append(dict(id=name, prompt=text))
        guard, rows, outputs = batch.run(root/arm, tasks, budget)
        for row, (_, question, expected), raw in zip(rows, questions, outputs):
            route = routes[row['id']]
            assisted = arm == 'tool' and route in ('optimization', 'math', 'exact-text')
            value = None
            if row['finish'] == 'stop':
                value = calculator.run(question, raw) if assisted else raw.strip()
            if value is not None:
                value = value.replace(', ', ',')
            row.update(selected=route, assisted=assisted, valid=value is not None,
                       passed=value == expected)
        record = dict(rows=rows, guard=guard, passed=sum(r['passed'] for r in rows))
        write(root/(arm+'.json'), record)
        summary[arm] = record['passed']
        print(arm, summary[arm], '/', len(questions), flush=True)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--final', action='store_true')
    group.add_argument('--fresh', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    if args.fresh:
        from quality.loop51.fresh import tasks
        bank = tasks()
    else:
        bank = challenges() if args.final else examples()
    compare(private(args.work), bank,
            ['direct', 'automatic', 'profile', 'tool'] if args.final else ['direct', 'profile', 'tool'],
            1536 if args.final else 512)
