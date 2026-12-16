"""Apply the existing throughput gates to the new baseline, calls and dispatch."""
import json
from pathlib import Path
from statistics import median
import sys

from jetson.speed71.report import report, ORDER, GROUPS
from jetson.speed84.bundle import groups, FRESH


def evaluate(root, *, fresh=FRESH):
    if (root/'exit').read_text().strip() != '0':
        raise ValueError('Unfinished experiment or failed restoration')
    result = report(root, jobs=groups(fresh), fresh=fresh)
    calls = {'A': [], 'B': []}
    first = {'A': [], 'B': []}
    for i, arm in enumerate(ORDER):
        caller = json.loads((root/f'{i}.caller.json').read_text())
        if caller['candidate_dispatch'] != (arm == 'B') or caller['timings']['cache_n']:
            raise ValueError('Recheck dispatch and cache')
        calls[arm].append(caller)
        rows = list(map(json.loads,(root/f'{i}.jsonl').read_text().splitlines()))
        first[arm].extend(r['first_s'] for r in rows if r['case'] in sum(GROUPS, ()))
    for arm in calls:
        result[arm]['median_first_s'] = round(median(first[arm]), 5)
        result[arm]['callers_correct'] = sum(c['correct'] is True and c['finish']=='stop' for c in calls[arm])
    result['matched_callers'] = sum(a['sha256']==b['sha256'] for a,b in zip(calls['A'],calls['B'],strict=True))
    result['qualifies'] &= result['matched_callers'] == result['A']['callers_correct'] == result['B']['callers_correct'] == 3
    return result


if __name__=='__main__':
    print(json.dumps(evaluate(Path(sys.argv[1])), indent=2, allow_nan=False))
