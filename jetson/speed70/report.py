"""Recompute the six-task reference without reading any generated source."""
import csv
import json
import math
from pathlib import Path
import sys

GROUPS = (('stock','tiles','sphere'), ('calendar','runsort','quota'))


def summary(rows, guard):
    if [r['case'] for r in rows] != [case for pair in zip(*GROUPS) for case in pair]:
        raise ValueError('Missing or reordered coding jobs')
    for row in rows:
        t = row['timings']
        if (t['cache_n'] or row['route'] != 'coding' or row['finish'] != 'stop' or
                not all(math.isfinite(v) and v > 0 for v in (t['predicted_n'], t['predicted_ms'], row['total_s']))):
            raise ValueError('Invalid timing')
    if len(guard) < 2:
        raise ValueError('Missing guard trace')
    peak = max(float(r['max_C']) for r in guard)
    floor = min(int(r['available_MiB']) for r in guard)
    if not (0 < peak < 75 and floor >= 1200):
        raise ValueError('Check device guard')
    def rates(names):
        selected = [row for row in rows if row['case'] in names]
        n = sum(row['timings']['predicted_n'] for row in selected)
        dt = sum(row['timings']['predicted_ms'] for row in selected) / 1000
        wall = sum(row['total_s'] for row in selected)
        return dict(tokens=n, generation_s=round(dt, 5), wall_s=round(wall, 4),
                    generation_tps=round(n/dt, 4), wall_tps=round(n/wall, 4))
    return dict(original=rates(GROUPS[0]), newer=rates(GROUPS[1]), combined=rates(sum(GROUPS, ())),
                differences={r['case']:r['different'] for r in rows if r['different']},
                max_C=peak, min_MiB=floor)


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    rows = [json.loads(line) for line in (folder/'rows.jsonl').read_text().splitlines()]
    print(json.dumps(summary(rows, list(csv.DictReader((folder/'guard.csv').read_text().splitlines()))), indent=2))
