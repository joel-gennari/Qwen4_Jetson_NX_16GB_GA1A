"""Build aggregate reports, stripping all code, prompt content and private paths."""
import argparse
from collections import Counter
import json
from pathlib import Path

from quality.bench51.data import SUITES, CONFIRM
from quality.loop51.campaign import MENU, functional, write


def load(path):
    return json.loads(path.read_text())


def policy_report(record, n):
    rows = record['rows']
    ids = {r['id'] for r in rows}
    guards = record['guards']
    if (len(ids) != len(rows) or len(rows) != n or ids != set(record['grades'])
            or ids != set(record['routes']) or not guards
            or max(g['max_C'] for g in guards) >= 75 or min(g['min_MiB'] for g in guards) < 1200
            or any(r['route'] != 'coding' or r['cache_n'] or not r['thought'] for r in rows)
            or record['outcomes'] != Counter(record['grades'].values())
            or record['solved'] != record['outcomes'].get('pass', 0)):
        raise ValueError('Incomplete or inconsistent measurements')
    return dict(solved=record['solved'], total=n, including_wrappers=functional(record),
                outcomes=record['outcomes'], routes=dict(Counter(record['routes'].values())),
                gained=record['won'], lost=record['lost'], seconds=record['seconds'],
                tokens=record['tokens'], max_C=max(g['max_C'] for g in guards),
                min_MiB=min(g['min_MiB'] for g in guards),
                grades=record['grades'])


def report(work):
    result = {}
    for name, (_, _, _, size) in SUITES.items():
        root = work/name
        decision = load(root/'decision.json')
        out = dict(decision=decision)
        for split, n, field in [('dev', size, 'development'), ('confirm', CONFIRM, 'confirmation')]:
            if field not in decision:
                continue
            out[split] = {}
            for policy in MENU:
                if policy not in decision[field]:
                    continue
                scores = policy_report(load(root/split/(policy+'.json')), n)
                if scores['solved'] != decision[field][policy]:
                    raise ValueError('Score mismatch')
                out[split][policy] = scores
        result[name] = out
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    write(args.output, report(args.work))
