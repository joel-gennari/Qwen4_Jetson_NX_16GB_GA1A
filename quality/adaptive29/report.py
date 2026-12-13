"""Validate and summarize sanitized records without reading private answers."""
import json
from pathlib import Path
from statistics import median
import sys

from quality.adaptive29.cases import EXTENDED, fresh
from quality.adaptive29.probes import verify as verify_probes
from quality.adaptive29.sweep import HISTORY, check, schedule
from quality.direct25.client import digest
from quality.direct25.report import ROOT as PREVIOUS, totals

ROOT = Path('results/2026-12-13/lab-29')


def records(folder, stage):
    return json.loads((folder / (stage + '.json')).read_text())


def verify(data, stage):
    rows = data['rows']
    if not (0 < data['max_C'] < 75 and data['min_MiB'] >= 1200 and 0 < data['load_s'] <= 120
            and data['samples'] >= sum(r['wall_s'] for r in rows)):
        raise ValueError('Guard, duration or startup failure')
    historical = stage == 'history'
    if historical:
        controls = {(r['name'], r['direct']): r for r in records(PREVIOUS, stage)['rows']}
        jobs = [(name, controls[name, False]['prompt_sha256']) for name in HISTORY]
    else:
        jobs = [(name, digest(body['messages'][0]['content'])) for name, body in fresh()]
    lengths = {}
    for row, task in zip(rows, schedule(jobs), strict=True):
        check(row)
        name, sha, width, direct = task
        n = row['prompt_tokens']
        if (name, sha, width, direct) != (row['name'], row['prompt_sha256'], row['request'], row['direct']):
            raise ValueError('Unexpected request or order')
        if (lengths.setdefault(name, n) != n or row['budget'] != (512 if historical else 0)
                or not 0 < row['tokens'] <= (1536 if historical else 128)
                or row['finish'] not in ('length', 'stop') or not 0 < row['wall_s'] <= 240
                or not 0 < row['generation_ms'] <= 1000 * row['wall_s']
                or not 0 < row['prompt_ms'] <= 1000 * row['wall_s']
                or (row['first_s'] is not None and not 0 < row['first_s'] <= row['wall_s'])):
            raise ValueError('Invalid timings, sample or budget')
        if historical:
            control = controls[name, direct]
            if n != control['prompt_tokens']:
                raise ValueError('Different historical length')
            if width is None and any(row[k] != control[k] for k in (
                    'answer_sha256', 'checks', 'proposed', 'accepted', 'rounds', 'peak')):
                raise ValueError('Historical control changed')
        elif (name in EXTENDED) != (n > 512) or n <= 128:
            raise ValueError('Wrong prompt size group')
        missing = row['status'] in ('format', 'cutoff')
        if ((row['finish'] == 'length') != (row['status'] == 'cutoff') or row['grade_s'] <= 0
                or len(row['checks']) != (0 if missing else 110 if historical else 82)
                or (row['status'] == 'pass') != (set(row['checks']) == {'pass'})):
            raise ValueError('Grade or coverage mismatch')


def arm(rows, reference):
    stats = totals(rows)
    solved = {r['name'] for r in rows if r['status'] == 'pass'}
    before = {r['name'] for r in reference if r['status'] == 'pass'}
    seen = [r['first_s'] for r in rows if r['first_s'] is not None]
    stats.update(
        grade_s=round(sum(r['grade_s'] for r in rows), 4),
        median_prompt_ms=round(median(r['prompt_ms'] for r in rows), 3),
        median_first_answer_s=round(median(seen), 4) if seen else None,
        missing_answers=len(rows)-len(seen),
        chunks=sum(r['chunks'] for r in rows),
        changed=[r['name'] for r, c in zip(rows, reference, strict=True) if r['answer_sha256'] != c['answer_sha256']],
        gained=sorted(solved-before), lost=sorted(before-solved),
        cutoffs=sum(r['status'] == 'cutoff' for r in rows),
        format_failures=sum(r['status'] == 'format' for r in rows))
    return stats


def comparison(data, stage):
    verify(data, stage)
    rows = data['rows']
    result = {key: value for key, value in data.items() if key != 'rows'}
    for direct in (False, True):
        group = {}
        reference = [r for r in rows if r['direct'] == direct and r['request'] is None]
        for width in ([None, 128] if stage == 'history' else [None, 128, 'auto']):
            subset = [r for r in rows if r['direct'] == direct and r['request'] == width]
            stats = arm(subset, reference)
            if stage == 'fresh':
                stats['missed_after_public_pass'] = [r['name'] for r in subset
                                                    if r['checks'][:2] == ['pass']*2 and r['status'] != 'pass']
                for label, extended in [('short_input', False), ('extended_input', True)]:
                    selected = [r for r in subset if (r['name'] in EXTENDED) == extended]
                    stats[label] = dict(solves=sum(r['status'] == 'pass' for r in selected),
                                        median_prompt_ms=round(median(r['prompt_ms'] for r in selected), 3),
                                        largest=max(r['largest'] for r in selected))
            group[str(width or 'default')] = stats
        if stage == 'fresh':
            control = group['default']
            for width in ('128', 'auto'):
                candidate = group[width]
                candidate['qualifies_for_replication'] = (
                    bool(candidate['gained']) and not candidate['lost']
                    and candidate['format_failures'] <= control['format_failures']
                    and candidate['cutoffs'] <= control['cutoffs']
                    and candidate['solves_hour'] >= control['solves_hour'])
        result['direct' if direct else 'drafting'] = group
    if stage == 'history':
        small, = records(PREVIOUS, 'small')['rows']
        cap, = [r for r in rows if r['name'] == small['name'] and r['request'] == 128 and r['direct']]
        result['physical_128_match'] = small['answer_sha256'] == cap['answer_sha256']
    else:
        fixed = {(r['name'], r['direct'], r['batch']): r for r in rows if r['request'] != 'auto'}
        result['auto_mismatches'] = [
            [r['name'], r['direct']] for r in rows if r['request'] == 'auto'
            and any(r[k] != fixed[r['name'], r['direct'], r['batch']][k]
                    for k in ('answer_sha256', 'checks', 'proposed', 'accepted', 'chunks', 'largest'))]
    return result


def summary(folder=ROOT):
    verify_probes(records(folder, 'probes'))
    return {stage: comparison(records(folder, stage), stage) for stage in ('history', 'fresh')}


if __name__ == '__main__':
    print(json.dumps(summary(*map(Path, sys.argv[1:])), indent=2))
