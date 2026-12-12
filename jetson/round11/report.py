"""Validate the matched trials against the frozen T7 responses and pool timings."""
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

from compare import SCHEDULE

T7 = Path(__file__).resolve().parents[2]/'results/2026-12-12/lab-07/t7'


def references():
    return {r['case']: r for name in ('code', 'sustained')
            for r in map(json.loads, (T7/f'{name}.jsonl').read_text().splitlines())}


def validate(row, ref):
    t = row['timings']
    if (row['sha256'] != hashlib.sha256(ref['answer'].encode()).hexdigest()
            or row['case'] != ref['case'] or row['finish'] != ref['finish']
            or row['route'] != ref.get('route', 'coding')
            or (row['route'] == 'edits' and row.get('reference_ast') is not True)
            or t['cache_n'] != 0 or t['predicted_n'] != ref['timings']['predicted_n']
            or t['prompt_n'] != ref['timings']['prompt_n']):
        raise ValueError('Answer, route or request changed')
    if not (0 < t['predicted_ms']/1000 <= row['total_s'] < math.inf
            and 0 < row['first_s'] <= row['total_s']):
        raise ValueError('Invalid timing')


def pooled(rows):
    seconds = sum(r['timings']['predicted_ms'] for r in rows)/1000
    wall = sum(r['total_s'] for r in rows)
    tokens = sum(r['timings']['predicted_n'] for r in rows)
    return dict(tokens=tokens, generation_s=seconds, wall_s=wall,
                tps=tokens/seconds, wall_tps=tokens/wall)


def compare(arms, arm, control):
    base, candidate = arms[control], arms[arm]
    changes = {k: 100*(candidate[k]['tps']/base[k]['tps']-1) for k in ('sustained','coding','edits')}
    wins = sum(candidate[k]['tps'] > base[k]['tps'] for k in ('stock','tiles','sphere'))
    wall = 100*(candidate['sustained']['wall_tps']/base['sustained']['wall_tps']-1)
    passed = (changes['sustained'] >= 1 and min(changes['coding'],changes['edits']) >= -2
              and wins >= 2 and wall > 0 and min(candidate['min_MiB'],base['min_MiB']) >= 1850)
    return dict(control=control, arm=arm, generation_pct=changes, sustained_wall_pct=wall,
                faster_cases=wins, meets_screen=passed)


def report(out):
    refs = references()
    arms = {a: {} for a in 'ABC'}
    if (out/'exit').read_text().strip() != '0':
        raise ValueError('Trial did not complete')
    for i, (arm, keys) in enumerate(SCHEDULE):
        if (out/f'{i}.exit').read_text().strip() != '0':
            raise ValueError('Guard or trial failure')
        with (out/f'{i}.csv').open() as f:
            samples = list(csv.DictReader(f))
        peak = max(float(s['max_C']) for s in samples)
        free = min(int(s['available_MiB']) for s in samples)
        if any(not 0 < float(s['max_C']) < 75 for s in samples) or free < 1200:
            raise ValueError('Review guard readings')
        data = arms[arm]
        data['peak_C'] = max(peak, data.get('peak_C',0))
        data['min_MiB'] = min(free, data.get('min_MiB',free))
        expected = (list(refs)[:8] if 'stock' in keys else []) + keys
        rows = list(map(json.loads,(out/f'{i}.jsonl').read_text().splitlines()))
        for name, row in zip(expected, rows, strict=True):
            validate(row, refs[name])
            group = 'sustained' if name in keys else row['route']
            data.setdefault(group,[]).append(row)
            if name in keys:
                data[name] = pooled([row])
    for data in arms.values():
        for group in ('coding','edits','sustained'):
            data[group] = pooled(data[group])
    return dict(arms=arms, comparisons=[compare(arms,k,b) for k,b in ('BA','CA','CB')])


def rounded(obj):
    if isinstance(obj,dict):
        return {k:rounded(v) for k,v in obj.items()}
    if isinstance(obj,list):
        return [rounded(x) for x in obj]
    return round(obj,4) if isinstance(obj,float) else obj


if __name__ == '__main__':
    print(json.dumps(rounded(report(Path(sys.argv[1]))),indent=2))
