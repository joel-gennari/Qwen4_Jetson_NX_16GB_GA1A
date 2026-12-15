"""Validate and compare compact scores only after both isolated runs have finished."""
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

from quality.variants61.cases import CASES, grade
from quality.variants61.prepare import jobs

QUANTS = ('IQ1_M', 'IQ2_XXS')


def require(value, why):
    if not value:
        raise ValueError(why)


def score(rows):
    expected = [(job['id'], job['example']) for job in jobs()]
    require([(row['id'], row['example']) for row in rows] == expected, 'Missing or reordered jobs')
    cases = {c.id: c for c in CASES}
    for row in rows:
        require(type(row['example']) is bool, 'Invalid condition')
        require(row['choice'] in (None, 'A', 'B', 'C', 'D'), 'Unexpected answer value')
        require(row['finish'] in ('stop', 'length') and type(row['thought']) is bool,
                'Invalid completion')
        require(all(type(row[k]) is int for k in ('input', 'generated', 'proposed', 'accepted'))
                and all(type(row[k]) in (int, float) and math.isfinite(row[k])
                        for k in ('seconds', 'generation_ms')), 'Invalid measurement type')
        require(0 < row['input'] <= 8192-3072 and 0 < row['generated'] <= 3072 and
                row['seconds'] > 0 and row['generation_ms'] > 0 and
                0 <= row['accepted'] <= row['proposed'], 'Invalid measurements')
    return {name: {
        'grades': {r['id']: grade(cases[r['id']], r['choice']) if r['finish'] == 'stop'
                   else 'cutoff' for r in group},
        'seconds': round(sum(r['seconds'] for r in group), 3),
        'generated': sum(r['generated'] for r in group),
        'generation_ms': round(sum(r['generation_ms'] for r in group), 3),
        'draft_proposed': sum(r['proposed'] for r in group),
        'draft_accepted': sum(r['accepted'] for r in group),
        'thinking_signals': sum(r['thought'] for r in group),
    } for name, group in (('direct', [r for r in rows if r['example'] is False]),
                           ('example', [r for r in rows if r['example'] is True]))}


def compare(a, b):
    wins = lambda group: {k for k, grade in group['grades'].items() if grade == 'pass'}
    before, after = wins(a), wins(b)
    return dict(gained=sorted(after-before), lost=sorted(before-after))


def summary(root):
    require((root/'exit').read_text().strip() == '0', 'Trial failed')
    dispatch = (root/'dispatch').read_text().splitlines()
    require((root/'state.before').read_text() == 'running' and
            'Restored chat' in dispatch, 'Missing restoration evidence')
    phases = [q+suffix for suffix in ('-stock', '-boost') for q in QUANTS]
    require([line for line in dispatch if line.startswith('Startup passed ')] ==
            ['Startup passed '+phase for phase in phases], 'Missing startup check')
    expected = json.dumps(jobs(), ensure_ascii=False).encode()
    require((root/'jobs.json').read_bytes() == expected, 'Prompt drift')
    stats = json.loads((root/'stats.json').read_text())
    require(set(stats) == {q+s for q in QUANTS for s in ('', '-stock')}, 'Missing phase')
    for phase in stats.values():
        require(phase['samples'] > 0 and 0 < phase['peak_C'] < 75 and phase['min_MiB'] >= 1200,
                'Invalid phase telemetry')
    with (root/'guard.csv').open() as stream:
        samples = list(csv.DictReader(stream))
    require(samples and all(0 < float(r['max_C']) < 75 and int(r['available_MiB']) >= 1200
                            for r in samples), 'Guard exceeded')
    peak = max(float(r['max_C']) for r in samples)
    low = min(int(r['available_MiB']) for r in samples)
    records = [[json.loads(line) for line in (root/(q+'-boost.jsonl')).read_text().splitlines()]
               for q in QUANTS]
    require([r['input'] for r in records[0]] == [r['input'] for r in records[1]],
            'Rendered token counts differ')
    arms = {q: score(rows) for q, rows in zip(QUANTS, records)}
    normalized = {}
    if any('normalized' in r for rows in records for r in rows):
        for q, rows in zip(QUANTS, records):
            require(all('normalized' in r and (r['choice'] is None or r['choice'] == r['normalized'])
                        for r in rows), 'Inconsistent normalized choices')
            groups = score([dict(r, choice=r['normalized']) for r in rows])
            normalized[q] = {k: dict(Counter(v['grades'].values())) for k, v in groups.items()}
    for q in QUANTS:
        for arm in arms[q].values():
            arm['totals'] = dict(Counter(arm['grades'].values()))
    delta = {mode: compare(arms[QUANTS[0]][mode], arms[QUANTS[1]][mode])
             for mode in ('direct', 'example')}
    examples = {q: compare(arms[q]['direct'], arms[q]['example']) for q in QUANTS}
    return dict(prompts_sha256=hashlib.sha256(expected).hexdigest(), context=8192, reasoning=512,
                max_tokens=3072, startup_passes=phases, restored=True, peak_C=peak, min_MiB=low,
                telemetry=stats, scores=arms,
                precision_changes=delta, example_changes=examples,
                **({'normalized_totals': normalized} if normalized else {}))


if __name__ == '__main__':
    print(json.dumps(summary(Path(sys.argv[1])), indent=2))
