"""Validate and summarize public counters and synthetic grades."""
import json
from pathlib import Path
import re
from statistics import median
import sys

from quality.direct25.report import ROOT as PREVIOUS, totals
from quality.selective28.sweep import MODES, TASKS, check, schedule

ROOT = Path('results/2026-12-13/lab-28')


def validate(data):
    rows = data['rows']
    if (not 0 < data['max_C'] < 75 or data['min_MiB'] < 1200 or not 0 < data['load_s'] <= 120
            or data['samples'] < sum(r['wall_s'] for r in rows)
            or not re.fullmatch('[0-9a-f]{64}', data['library_sha256'])):
        raise ValueError('Guard, load or build')
    expected = [(name, mode) for name, mode, _ in schedule([(name, {}) for name in TASKS])]
    if [(r['name'], r['mode']) for r in rows] != expected:
        raise ValueError('Changed order')
    prior = {(r['name'], r['direct']): r for stage in ('history', 'fresh')
             for r in json.loads((PREVIOUS/(stage+'.json')).read_text())['rows'] if r['budget'] == 512}
    for r in rows:
        check(r)
        ref = prior[r['name'], r['direct']]
        if any(r[k] != ref[k] for k in ('prompt_sha256', 'prompt_tokens')):
            raise ValueError('Changed request')
        if (r['mode'] in ('automatic', 'direct')
                and any(r[k] != ref[k] for k in ('answer_sha256', 'status', 'checks'))):
            raise ValueError('Changed control')
        if (not 0 < r['generation_ms'] <= r['wall_s']*1000 or r['wall_s'] > 240
                or not 0 < r['first_s'] <= r['wall_s'] or r['tokens'] > 1536
                or r['finish'] not in ('stop', 'length') or r['grade_s'] <= 0
                or not re.fullmatch('[0-9a-f]{64}', r['answer_sha256'])
                or (r['peak'] != 0 if r['direct'] else not 0 < r['peak'] <= 48)):
            raise ValueError('Request controls')
        for phase in ('before', 'after'):
            if set(r[phase]) != {'rounds', 'proposed', 'accepted'}:
                raise ValueError('Missing activity')
        size = 0 if r['status'] in ('format', 'cutoff') else len(ref['checks'])
        if (len(r['checks']) != size or (r['status'] == 'pass') != (set(r['checks']) == {'pass'})
                or (r['finish'] == 'length') != (r['status'] == 'cutoff')):
            raise ValueError('Grade or coverage')


def summary(data):
    validate(data)
    arms = {mode: [r for r in data['rows'] if r['mode'] == mode] for mode in MODES}
    result = {mode: totals(rows) for mode, rows in arms.items()}
    ordinary = result['automatic']
    base = {r['name'] for r in arms['automatic'] if r['status'] == 'pass'}
    for mode, rows in arms.items():
        score = result[mode]
        solved = {r['name'] for r in rows if r['status'] == 'pass'}
        score.update(gained=sorted(solved-base), lost=sorted(base-solved),
                     median_first_s=round(median(r['first_s'] for r in rows), 4),
                     trimmed=sum(r['trim'] for r in rows))
        for phase in ('before', 'after'):
            score[phase] = {key: sum(r[phase][key] for r in rows) for key in ('rounds','proposed','accepted')}
        if mode in ('answer', 'reasoning'):
            for control in ('automatic', 'direct'):
                score['matching_'+control] = [r['name'] for r, ref in zip(rows, arms[control], strict=True)
                                              if r['answer_sha256'] == ref['answer_sha256']]
            score['advance'] = bool(
                score['gained'] and not score['lost'] and data['min_MiB'] >= 1850
                and score['solves_hour'] > ordinary['solves_hour']
                and score['request_grade_s'] <= .9*result['direct']['request_grade_s']
                and all(r['status'] not in ('format', 'cutoff') or r['status'] == ref['status']
                        for r, ref in zip(rows, arms['automatic'], strict=True)))
    return result


if __name__ == '__main__':
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT/'records.json'
    print(json.dumps(summary(json.loads(source.read_text())), indent=2))
