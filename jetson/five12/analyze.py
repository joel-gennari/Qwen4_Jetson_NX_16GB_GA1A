"""Validate matched depth-four trials, separate performance and output changes."""
import csv
import json
import math
from pathlib import Path
import re
import sys

from trial import EXACT, ORDER, PAIRS, cases, settings, signature
from report import compare, pooled, rounded

LONG = [key for key, _ in PAIRS]
FRESH = [key for _, key in PAIRS]
CHECKS = ['check_'+key for key in FRESH]
EDITS = ['cart','events','rename_key']


def metrics(rows):
    t = [row['timings'] for row in rows]
    proposed = sum(item.get('draft_n',0) for item in t)
    accepted = sum(item.get('draft_n_accepted',0) for item in t)
    return dict(**pooled(rows), proposed=proposed, accepted=accepted,
                acceptance=accepted/proposed if proposed else None,
                first_s=sum(r['first_s'] for r in rows)/len(rows))


def validate(row, task, arm, mode):
    t = row['timings']
    name, _, limit, _ = task
    proposed, accepted = t.get('draft_n', 0), t.get('draft_n_accepted', 0)
    if (row['case'] != name or 'answer' in row or row['arm'] != arm or row['depth'] != 4
            or (row['gpu'],row['min_prob']) != settings(mode,arm)
            or row['route'] != ('edits' if name in EDITS else 'coding')
            or row['finish'] not in ('stop','length') or t['cache_n'] != 0
            or not re.fullmatch('[0-9a-f]{64}',row['sha256'])
            or not 0 < t['predicted_n'] <= limit or t['prompt_n'] <= 0
            or ('draft_n' in t) != ('draft_n_accepted' in t)
            or any(type(n) is not int for n in (proposed, accepted, t['predicted_n'], t['prompt_n']))
            or not 0 <= accepted <= proposed or accepted > t['predicted_n']
            or (name in LONG + FRESH and not proposed)
            or not 0 < t['predicted_ms']/1000 <= row['total_s'] < math.inf
            or not 0 < row['first_s'] <= row['total_s']):
        raise ValueError('Invalid row for '+name)


def summarize(out):
    mode = (out/'mode').read_text().strip()
    if (out/'exit').read_text().strip() != '0':
        raise ValueError('Incomplete trial')
    arms = {'A':{},'B':{}}
    runs = {'A':{},'B':{}}
    for i, (arm, pair) in enumerate(ORDER):
        if (out/f'{i}.exit').read_text().strip() != '0':
            raise ValueError('Guard failed')
        data = arms[arm]
        with (out/f'{i}.csv').open() as stream:
            samples = list(csv.DictReader(stream))
        if not samples:
            raise ValueError('No telemetry')
        for sample in samples:
            temp, free = float(sample['max_C']), int(sample['available_MiB'])
            if not 0 < temp < 75 or free < 1200:
                raise ValueError('Unsafe sample')
            data['peak_C'] = max(data.get('peak_C',0), temp)
            data['min_MiB'] = min(data.get('min_MiB',free), free)
        rows = map(json.loads, (out/f'{i}.jsonl').read_text().splitlines())
        for row, (task, _) in zip(rows, cases(pair), strict=True):
            validate(row,task,arm,mode)
            runs[arm][task[0]] = row

    for arm, rows in runs.items():
        data = arms[arm]
        short = [k for k in rows if k not in LONG+FRESH+EDITS+CHECKS]
        for key, names in [('coding',short),('edits',EDITS[:2]),('sustained',LONG),('fresh',FRESH)]:
            data[key] = metrics([rows[k] for k in names])
        for k in LONG+FRESH:
            data[k] = pooled([rows[k]])
        data['cutoffs'] = [k for k,r in rows.items() if r['finish'] == 'length']
        data['matched_edits'] = [k for k in EDITS if rows[k]['reference_ast'] and k not in data['cutoffs']]
        data['solves'] = [k for k in CHECKS if rows[k]['correct'] and k not in data['cutoffs']]
        data['invalid_syntax'] = [k for k in LONG+FRESH+short if rows[k]['syntax'] is not True]

    changes = [k for k in runs['A'] if signature(runs['A'][k]) != signature(runs['B'][k])]
    if mode in EXACT and changes:
        raise ValueError('CUDA parity failure')
    if any(runs['A'][k]['timings']['prompt_n'] != runs['B'][k]['timings']['prompt_n'] for k in runs['A']):
        raise ValueError('Input length changed')
    control = compare(arms,'B','A')
    a, b = arms['A'], arms['B']
    fresh_wins = sum(b[k]['tps'] > a[k]['tps'] for k in FRESH)
    fresh_gain = {k:100*(b['fresh'][k]/a['fresh'][k]-1) for k in ('tps','wall_tps')}
    changed_proposals = any(runs['A'][k]['timings'].get('draft_n',0) !=
                            runs['B'][k]['timings'].get('draft_n',0) for k in LONG+FRESH)
    passed = (control['meets_screen'] and (mode in EXACT or changed_proposals) and fresh_wins >= 2 and fresh_gain['tps'] >= 1
              and fresh_gain['wall_tps'] > 0 and b['matched_edits'] == EDITS
              and set(a['solves']) <= set(b['solves'])
              and set(b['cutoffs']) <= set(a['cutoffs']) <= {'groups','bisect'}
              and set(b['invalid_syntax']) <= set(a['invalid_syntax'])
              and not set(b['invalid_syntax']).intersection(LONG+FRESH))
    return rounded(dict(mode=mode, arms=arms, control=control, fresh_gain_pct=fresh_gain,
                        fresh_wins=fresh_wins, changed_proposals=changed_proposals, changed_cases=changes, meets_screen=passed,
                        both_long_rates_at_50=all(b[k]['tps'] >= 50 for k in ('sustained','fresh'))))


if __name__ == '__main__':
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
