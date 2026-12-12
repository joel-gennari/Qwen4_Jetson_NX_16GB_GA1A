"""Score patch IDs against the independent key only after inference."""
import csv
import json
from pathlib import Path
import statistics
import sys

from quality.repairs.tasks import TASKS

HERE = Path(__file__).resolve().parent


def report(out):
    direct = (out/'frozen.sha256').read_bytes() == (HERE/'direct.sha256').read_bytes()
    if not direct and (out/'frozen.sha256').read_bytes() != (HERE/'frozen.sha256').read_bytes():
        raise ValueError('Unexpected client manifest')
    if (out/'exit').read_text().strip() != '0':
        raise ValueError('Failed run')
    key = json.loads((HERE.parent/'repairs/key.json').read_text())
    public = json.loads((HERE/'allowed.json').read_text())
    probe, *rows = map(json.loads, (out/'rows.jsonl').read_text().splitlines())
    if not (probe['presence_penalty'] == 1.5 and probe['context'] == 32768
            and probe['distinct_controls'] and probe['default_high']):
        raise ValueError('Invalid control settings')
    if [r['task'] for r in rows] != list(TASKS):
        raise ValueError('Incomplete or reordered trial')
    with (out/'guard.csv').open() as f:
        guard = list(csv.DictReader(f))
    peak = max(float(r['max_C']) for r in guard)
    ram = min(int(r['available_MiB']) for r in guard)
    if peak >= 75 or ram < 1200:
        raise ValueError('Guard triggered')
    retry = []
    for r in rows:
        k, steps = r['task'], r['steps']
        failed = steps[0]['patch'] not in public[k]
        if (direct and len(steps) != 1) or len(steps) != 1 + failed or steps[-1]['patch'] not in public[k]:
            raise ValueError('Invalid retry')
        if failed:
            retry.append(k)
        if any(s['finish'] != 'stop' or s['cached'] or s['observed']
               or s['patch'] not in key[k] or not 0 < s['wall_s'] <= 90
               or s['route'] not in ('coding', 'edits') for s in steps):
            raise ValueError('Invalid step')

    def score(limit):
        times = [sum(s['wall_s'] for s in r['steps'][:limit]) for r in rows]
        misses = {r['task']: key[r['task']][r['steps'][:limit][-1]['patch']] for r in rows}
        solved = [k for k, v in misses.items() if not v]
        return dict(solved=solved, failed_checks=sum(map(len, misses.values())),
                    wall_s=round(sum(times), 3), median_s=round(statistics.median(times), 3),
                    worst_s=max(times), solves_per_hour=round(3600*len(solved)/sum(times), 2),
                    tokens=sum(s['generated'] for r in rows for s in r['steps'][:limit]))

    first, final = score(1), score(2)
    if direct:
        return dict(peak_C=peak, min_available_MiB=ram, direct=first,
                    expected_uniform_wins=round(sum(1/len(public[k]) for k in TASKS), 3))
    wins = sorted(set(final['solved']) - set(first['solved']))
    losses = sorted(set(first['solved']) - set(final['solved']))
    qualifies = len(wins) >= 2 and not losses and final['solves_per_hour'] > first['solves_per_hour']
    return dict(peak_C=peak, min_available_MiB=ram, retries=retry, first=first, final=final,
                wins=wins, losses=losses, qualifies=qualifies,
                expected_uniform_retry_wins=round(sum(1/len(public[k]) for k in retry), 3))


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])), indent=2))
