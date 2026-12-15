"""Inspect complete trials offline. Never include answer text in the published report."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

from quality.repair62.prepare import schedule
from quality.variants61.cases import CASES as CHOICES, grade as letter_grade


def require(condition, message):
    if not condition:
        raise ValueError(message)


def metrics(rows):
    tokens = sum(r['generated'] for r in rows)
    generation = sum(r['generation_ms'] for r in rows)
    seconds = sum(r['seconds'] for r in rows)
    return dict(tokens=tokens, generation_ms=round(generation, 3), seconds=round(seconds, 4),
                tokens_s=round(1000*tokens/generation, 3), wall_tokens_s=round(tokens/seconds, 3),
                accepted=sum(r['accepted'] for r in rows), proposed=sum(r['proposed'] for r in rows))


def speed(rows):
    groups = {a: [r for r in rows if r['arm'] == a] for a in 'ABC'}
    summary = {a: metrics(g) for a, g in groups.items()}
    comparisons = {}
    for base, candidate in ('AB', 'BC'):
        a, b = summary[base], summary[candidate]
        pairs = list(zip(groups[base], groups[candidate]))
        require(len(pairs) == 3 and all(x['id'] == y['id'] and x['input'] == y['input']
                                        for x, y in pairs), 'Unmatched timing prompts')
        wins = sum(x['generated']*y['generation_ms'] < y['generated']*x['generation_ms']
                   for x, y in pairs)
        keys = ['finish', 'generated', 'sha256']
        if candidate == 'B':
            keys += ['accepted', 'proposed']
        changed = [x['id'] for x, y in pairs if any(x[k] != y[k] for k in keys)]
        improvement = (b['tokens']/b['generation_ms'])/(a['tokens']/a['generation_ms']) - 1
        qualified = (not changed and wins >= 2 and improvement >= .01 and
                     b['tokens']/b['seconds'] > a['tokens']/a['seconds'])
        comparisons[base+candidate] = dict(percent=round(100*improvement, 2), wins=wins,
                                           changed=changed, passed=qualified)
    return dict(arms=summary, comparisons=comparisons, samples=rows)


def delivery(rows):
    cases = {c.id: c for c in CHOICES}
    outcomes = {}
    for row in rows:
        require(row['finish'] == 'stop' and row['choice'] in (None, 'A', 'B', 'C', 'D') and
                row['normalized'] in (None, 'A', 'B', 'C', 'D') and
                (row['choice'] is None or row['normalized'] == row['choice']), 'Invalid choice')
        outcomes[row['id']] = {key: letter_grade(cases[row['id']], row[key])
                               for key in ('choice', 'normalized')}
    return outcomes


def read(root, mode):
    expected = json.dumps(dict(mode=mode, plan=schedule(mode)), ensure_ascii=False).encode()
    require((root/'schedule.json').read_bytes() == expected, 'Changed schedule')
    dispatch = (root/'dispatch').read_text().splitlines()
    require((root/'exit').read_text().strip() == '0' and 'Restored chat' in dispatch and
            (root/'state.before').read_text() == 'running' and
            (root/'profile.before').read_bytes() == (root/'profile.boost').read_bytes(),
            'Incomplete restoration')
    stats = json.loads((root/'stats.json').read_text())
    with (root/'guard.csv').open() as stream:
        samples = list(csv.DictReader(stream))
    require(samples and all(0 < float(r['max_C']) < 75 and int(r['available_MiB']) >= 1200
                            for r in samples), 'Guard exceeded')
    rows = []
    tags = []
    for i, (quant, arm, tasks) in enumerate(schedule(mode)):
        tag = f'{i}-{quant}-{arm}'
        tags.append(tag)
        phase = stats[tag]
        require(phase['samples'] > 0 and 0 < phase['peak_C'] < 75 and phase['min_MiB'] >= 1200,
                'Invalid phase metrics')
        batch = list(map(json.loads, (root/(tag+'.jsonl')).read_text().splitlines()))
        require([r['id'] for r in batch] == [t['id'] for t in tasks], 'Missing or reordered job')
        limit = 192 if mode == 'speed' else 3072
        for r in batch:
            require(r['finish'] in ('stop', 'length') and r['thought'] is (mode != 'speed')
                    and 0 < r['input'] <= 8192-limit and 0 < r['generated'] <= limit
                    and all(0 < r[k] and math.isfinite(r[k]) for k in ('seconds', 'generation_ms'))
                    and 0 <= r['accepted'] <= r['proposed'], 'Invalid completion')
            if mode == 'speed':
                require(set(r) == {'id', 'generated', 'input', 'seconds', 'generation_ms',
                                   'proposed', 'accepted', 'finish', 'thought', 'sha256'}
                        and r['proposed'] > 0 and len(r['sha256']) == 64, 'Invalid timing sample')
            rows.append(dict(r, quant=quant, arm=arm))
    require(list(stats) == tags and [s for s in dispatch if s.startswith('Startup passed ')]
            == ['Startup passed '+t for t in tags], 'Missing startup evidence')
    return dict(schedule_sha256=hashlib.sha256(expected).hexdigest(), telemetry=stats,
                peak_C=max(float(r['max_C']) for r in samples),
                min_MiB=min(int(r['available_MiB']) for r in samples), restored=True), rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['speed', 'code', 'format'])
    parser.add_argument('root', type=Path)
    parser.add_argument('--reviewed', action='store_true')
    parser.add_argument('--islower-check', action='store_true')
    args = parser.parse_args()
    require(not args.islower_check or args.mode == 'code', 'Code diagnostic only')
    header, rows = read(args.root, args.mode)
    if args.mode == 'code':
        require(args.reviewed, 'Review synthetic functions privately before grading')
        from quality.repair62.evaluate import evaluate
        result = evaluate(rows, islower_check=args.islower_check)
    else:
        result = speed(rows) if args.mode == 'speed' else delivery(rows)
    print(json.dumps(dict(header, result=result), indent=2))


if __name__ == '__main__':
    main()
