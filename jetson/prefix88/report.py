"""Validate matched replies, timings and cancellation records before summarizing."""
import json
import math
from pathlib import Path
from statistics import median
import sys

from jetson.prefix88.bench import ORDER, prompts


def compare(rows):
    cases = [(size, kind) for size, kind, *_ in prompts()] + [('cancel', 'abandon'), ('cancel', 'replace')]
    if len(rows) != len(ORDER) * len(cases):
        raise ValueError('Incomplete trial')
    arms = {'A': [], 'B': []}
    for i, arm in enumerate(ORDER):
        group = rows[i*len(cases):(i+1)*len(cases)]
        arms[arm].append(group)
        for j, (size, kind) in enumerate(cases):
            row = group[j]
            if (row['index'], row['arm'], row['size'], row['kind']) != (i, arm, size, kind):
                raise ValueError('Unexpected trial order')
            if not all(math.isfinite(row[k]) and row[k] > 0 for k in ('wall_ms', 'joules')):
                raise ValueError('Missing timing or board sample')
            if kind == 'abandon':
                if not 0 <= row['release_ms'] <= 5000:
                    raise ValueError('Stalled cancellation')
                continue
            if (not row['ok'] or row['stop'] != 'stop' or row['fresh'] <= 0 or row['cached'] < 0
                    or any(row[k] != rows[j][k] for k in ('digest', 'generated'))
                    or row['fresh']+row['cached'] != rows[j]['fresh']+rows[j]['cached']):
                raise ValueError('Check answer, token counts and completion')
    for j, (size, kind) in enumerate(cases):
        keys = ['wall_ms', 'release_ms' if kind == 'abandon' else 'cached']
        print(size, kind, *(median(run[j][k] for run in group) for group in arms.values() for k in keys))
    for key in ('wall_ms', 'joules'):
        for arm, runs in arms.items():
            print(key, arm, [round(sum(row[key] for row in run), 2) for run in runs])


if __name__ == '__main__':
    compare([json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()])
