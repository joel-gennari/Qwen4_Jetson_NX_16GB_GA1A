"""Check paired synthetic runs without retaining fresh model text."""
import csv
import json
import math
from pathlib import Path
import re
import sys

from pairs import ORDER, JOBS, PAIRS, compare as runner, extra
from report import compare, pooled, references, rounded, validate


def metrics(rows):
    proposed = sum(row['timings'].get('draft_n', 0) for row in rows)
    accepted = sum(row['timings'].get('draft_n_accepted', 0) for row in rows)
    return dict(**pooled(rows), first_s=sum(r['first_s'] for r in rows)/len(rows),
                proposed=proposed, accepted=accepted)


def load(out):
    refs = references()
    if (out/'exit').read_text().strip() != '0':
        raise ValueError('Incomplete trial')
    runs = {'A': {}, 'B': {}}
    for i, (arm, (old, new)) in enumerate(ORDER):
        if (out/f'{i}.exit').read_text().strip() != '0':
            raise ValueError('Guard failure')
        with (out/f'{i}.csv').open() as stream:
            samples = list(csv.DictReader(stream))
        run = runs[arm]
        for s in samples:
            temp, free = float(s['max_C']), int(s['available_MiB'])
            if not 0 < temp < 75 or free < 1200:
                raise ValueError('Unsafe sample')
            run['peak_C'] = max(temp, run.get('peak_C', 0))
            run['min_MiB'] = min(free, run.get('min_MiB', free))
        if not samples:
            raise ValueError('No telemetry')
        expected = [*runner.suite([old]), *extra(new)]
        rows = map(json.loads, (out/f'{i}.jsonl').read_text().splitlines())
        for ((name, _, limit, truth), edit), row in zip(expected, rows, strict=True):
            if name != row['case'] or 'answer' in row:
                raise ValueError('Unexpected row')
            t = row['timings']
            # llama.cpp can omit both draft fields if no proposal was made.
            proposed, accepted = t.get('draft_n', 0), t.get('draft_n_accepted', 0)
            if (('draft_n' in t) != ('draft_n_accepted' in t)
                    or any(type(n) is not int for n in (proposed, accepted, t['predicted_n'], t['prompt_n']))
                    or not 0 <= accepted <= proposed or accepted > t['predicted_n']
                    or not 0 < t['predicted_n'] <= limit or t['prompt_n'] <= 0):
                raise ValueError('Invalid token counts for '+name)
            if name in refs:
                validate(row, refs[name])
            else:
                if (row['route'] != ('edits' if edit else 'coding')
                        or t['cache_n'] != 0 or row['finish'] not in ('stop', 'length')
                        or not isinstance(row.get('sha256'), str)
                        or not re.fullmatch('[0-9a-f]{64}', row['sha256'])
                        or (truth is not None and type(row.get('correct')) is not bool)
                        or not 0 < t['predicted_ms']/1000 <= row['total_s'] < math.inf
                        or not 0 < row['first_s'] <= row['total_s']):
                    raise ValueError('Invalid fresh measurement')
            run[name] = row
    return runs


def summarize(out):
    runs = load(out)
    arms = {}
    for arm, rows in runs.items():
        data = {key: rows[key] for key in ('peak_C', 'min_MiB')}
        for group in ('coding','edits'):
            data[group] = metrics([rows[k] for k in list(references())[:8] if rows[k]['route']==group])
        for group, keys in [('sustained', [x[0] for x in PAIRS]), ('fresh', list(JOBS))]:
            data[group] = metrics([rows[k] for k in keys])
            for name in keys:
                data[name] = pooled([rows[name]])
        data['fresh_syntax'] = sum(rows[k]['syntax'] is True for k in JOBS)
        data['fresh_edit'] = rows['rename_key']['reference_ast']
        data['solves'] = sum(rows['check_'+k]['correct'] is True for k in JOBS)
        arms[arm] = data
    control = compare(arms, 'B', 'A')
    a, b = runs['A'], runs['B']
    mismatches = []
    for key in [*JOBS, *('check_'+k for k in JOBS), 'rename_key']:
        if (a[key]['sha256'] != b[key]['sha256'] or
                any(r[key]['finish'] != 'stop' for r in (a,b)) or
                any(a[key]['timings'][field] != b[key]['timings'][field]
                    for field in ('prompt_n', 'predicted_n'))):
            mismatches.append(key)
    fresh = {key:100*(arms['B']['fresh'][key]/arms['A']['fresh'][key]-1)
             for key in ('tps','wall_tps')}
    wins = sum(arms['B'][k]['tps'] > arms['A'][k]['tps'] for k in JOBS)
    passed = (control['meets_screen'] and not mismatches and wins >= 2 and
              fresh['tps'] >= 1 and fresh['wall_tps'] > 0 and
              all(d['fresh_edit'] is True and d['fresh_syntax'] == 3 for d in arms.values())
              and all(not a['check_'+k]['correct'] or b['check_'+k]['correct'] for k in JOBS))
    return rounded(dict(arms=arms, control=control, fresh_gain_pct=fresh, fresh_wins=wins,
                        fresh_mismatches=mismatches, meets_screen=passed))


if __name__ == '__main__':
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
