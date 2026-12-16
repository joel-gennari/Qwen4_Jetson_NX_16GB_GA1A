"""Validate order and count full decision, release and fallback costs."""
from collections import Counter
import json
from pathlib import Path

from jetson.partial90.trial import CASES, ORDER


def report(rows):
    if len(rows) != len(ORDER):
        raise ValueError('Incomplete comparison')
    for i, row in enumerate(rows):
        if (row['case'], row['arm']) != (CASES[i//2][0], ORDER[i]):
            raise ValueError('Unexpected case or arm')
        if (not row['cancelled'] or row['stop'] != 'stop' or
                not 0 <= row['saved'] <= row['available'] <= row['received'] or
                not 0 <= row['release_ms'] <= row['total_ms'] or
                (row['saved'] and not (row['first_ok'] and row['ok'] and not row['fallback']))):
            raise ValueError('Check termination, timing or reuse')
    for arm in 'AB':
        group = [r for r in rows if r['arm']==arm]
        print(arm, 'wall ms', round(sum(r['total_ms'] for r in group),1),
              'passed', sum(r['ok'] for r in group),
              'retained', sum(r['saved'] for r in group), '/', sum(r['received'] for r in group),
              'choices', dict(Counter(r['decision'] for r in group)))
    for i in range(0,len(rows),2):
        a,b = sorted(rows[i:i+2], key=lambda r:r['arm'])
        print(a['case'],a['total_ms'], b['total_ms'], b['saved'], b['decision'], b['first_ok'], b['ok'])


if __name__ == '__main__':
    folder = Path('results/2026-12-16/lab-90')
    for name in ('decision', 'native'):
        print(name)
        report([json.loads(line) for line in (folder/(name+'.jsonl')).read_text().splitlines()])
