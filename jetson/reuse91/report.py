"""Aggregate paired draft trials without storing prompts, answers or server logs."""
import json
from pathlib import Path
import re
import sys
from collections import Counter

ROOT = Path('results/2026-12-16/lab-91')


def collect(rows, log):
    # One warmup, then alternating interrupted and revised requests on one slot.
    tasks = []
    for route, offered, kept in re.findall(
            r'qwen4_route=(coding|edits) task=|ga1a_verified offered=(\d+) kept=(\d+)', log):
        if route:
            tasks.append(dict(route=route, offered=0, kept=0))
        elif tasks and int(kept) <= int(offered):
            tasks[-1]['offered'] += int(offered)
            tasks[-1]['kept'] += int(kept)
        else:
            raise ValueError('Unexpected verification record')
    if len(tasks) != 1+2*len(rows) or tasks[0]['offered'] or any(t['offered'] for t in tasks[1::2]):
        raise ValueError('Unexpected request sequence')
    return [dict(**r, **t) for r, t in zip(rows, tasks[2::2])]


def summary(rows):
    from jetson.partial90.trial import CASES, ORDER
    if len(rows) != len(ORDER):
        raise ValueError('Incomplete comparison')
    counts = {arm: Counter() for arm in 'AB'}
    for i, r in enumerate(rows):
        if ((r['case'], r['arm']) != (CASES[i//2][0], ORDER[i])
                or not r['cancelled'] or r['stop'] != 'stop'
                or not 0 <= r['kept'] <= min(r['offered'], r['tokens'])
                or (r['arm']=='A' and r['offered']) or not 0 < r['gen_ms'] <= r['wall_ms']
                or not 0 <= r['release_ms'] < r['wall_ms']):
            raise ValueError('Invalid comparison row')
        if i % 2 and any(r[k] != rows[i-1][k] for k in ('source_hash', 'available', 'route')):
            raise ValueError('Unmatched pair')
        counts[r['arm']].update({k:r[k] for k in ('ok','kept','offered','tokens','gen_ms','release_ms','wall_ms')})
    return counts


def read(name):
    return [json.loads(line) for line in (ROOT / (name+'.jsonl')).read_text().splitlines()]


if __name__ == '__main__':
    if sys.argv[1:] == ['--collect']:
        # Run inside the isolated trial directory on the Jetson.
        for row in collect(list(map(json.loads, Path('rows.jsonl').read_text().splitlines())),
                           Path('0.log').read_text()):
            print(json.dumps(row))
    else:
        for name in ('verified','prefix'):
            rows = read(name)
            for arm, c in summary(rows).items():
                print(name, arm, dict(c), 'decode t/s', round(c['tokens'] * 1000 / c['gen_ms'], 2))
            for i in range(0,len(rows),2):
                a,b = sorted(rows[i:i+2], key=lambda r:r['arm'])
                print(a['case'], a['wall_ms'], b['wall_ms'], b['kept'], b['offered'],
                      a['digest']==b['digest'], a['ok'], b['ok'])
