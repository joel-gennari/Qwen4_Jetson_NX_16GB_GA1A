"""Replay the controlled comparisons using only hashes, counts and timings."""
import json
from pathlib import Path
import sys

from quality.accuracy26.prepare import requests
from quality.accuracy26.sweep import schedule
from quality.direct25.client import digest
from quality.direct25.report import ROOT as PREVIOUS, totals

ROOT = PREVIOUS.parent/'lab-26'
MODES = ('direct', 'coding', 'edits')


def check_guard(run):
    if not (0 < run['max_C'] < 75 and run['min_MiB'] >= 1200 and 0 < run['load_s'] <= 120
            and run['samples'] >= sum(r['wall_s'] for r in run['rows'])):
        raise ValueError('Guard or load')


def check_measurements(row):
    if not (0 < row['tokens'] <= 128 and 0 < row['generation_ms'] <= row['wall_s'] * 1000
            and row['wall_s'] <= 240 and 0 <= row['accepted'] <= row['proposed']
            and row['finish'] in ('stop', 'length')):
        raise ValueError('Request measurements')
    status = row['status']
    if ((row['finish'] == 'length') != (status == 'cutoff') or row['grade_s'] <= 0
            or row['checked'] != (0 if status in ('format', 'cutoff') else 82)
            or not 0 <= row['passed'] <= row['checked']
            or (status == 'pass') != (row['passed'] == 82)):
        raise ValueError('Grade or coverage')


def check_run(run, width):
    check_guard(run)
    for row, (name, mode, payload) in zip(run['rows'], schedule(requests(), width), strict=True):
        expected = dict(name=name, mode=mode, width=width, penalty=payload['presence_penalty'],
                        budget=0, observed=False, cached=0, direct=mode == 'direct',
                        route='coding' if mode == 'coding' else 'edits',
                        prompt_sha256=digest(payload['messages'][0]['content']))
        if not expected.items() <= row.items():
            raise ValueError('Request controls')
        check_measurements(row)
        if mode == 'direct':
            if any(row[k] for k in ('rounds', 'proposed', 'accepted', 'peak')):
                raise ValueError('Proposed in Direct')
        elif not (row['rounds'] > 0 and row['peak'] <= row['proposed'] <= row['rounds'] * row['peak']
                  and width <= row['peak'] <= (width if mode == 'coding' else 48)):
            raise ValueError('Verification width')


def compare(rows, reference, mode):
    left = [r for r in rows if r['mode'] == reference]
    right = [r for r in rows if r['mode'] == mode]
    changed = {}
    for a, b in zip(left, right, strict=True):
        pos = b['first_vs_' + reference]
        if (a['name'] != b['name'] or (pos is None) != (a['answer_sha256'] == b['answer_sha256'])
                or (pos is not None and not 1 <= pos <= min(a['visible'], b['visible']) + 1)):
            raise ValueError('Divergence position')
        if pos is not None:
            changed[a['name']] = pos
    before, after = [{r['name'] for r in arm if r['status'] == 'pass'} for arm in (left, right)]
    return dict(first_difference=changed, gained=sorted(after - before), lost=sorted(before - after))


def group(rows):
    return dict(
        modes={m: totals([r for r in rows if r['mode'] == m]) for m in MODES},
        wider_than_dflash=[r['name'] for r in rows if r['peak'] > r['width']],
        coding_vs_direct=compare(rows, 'direct', 'coding'),
        edits_vs_direct=compare(rows, 'direct', 'edits'),
        edits_vs_coding=compare(rows, 'coding', 'edits'))


def summary(root):
    old = json.loads((PREVIOUS/'fresh.json').read_text())['rows']
    refs = {(r['name'], r['direct']): r for r in old if not r['budget']}
    result = {}
    for width in (4, 1, 2, 3):
        run = json.loads((root/f'depth{width}.json').read_text())
        check_run(run, width)
        rows = run.pop('rows')
        primary = [r for r in rows if r['penalty'] == 1.5]
        controls = [r for r in primary if r['direct'] or width == 4 and r['mode'] == 'edits']
        for r in rows:
            if r['prompt_tokens'] != refs[r['name'], r['direct']]['prompt_tokens']:
                raise ValueError('Prompt length')
        run['changed_vs_25'] = [r['name'] + '/' + r['mode'] for r in controls
                                if r['answer_sha256'] != refs[r['name'], r['direct']]['answer_sha256']]
        run['control_count'] = len(controls)
        run['token_count_mismatches'] = [r['name'] + '/' + r['mode'] for r in rows
                                         if r['tokens'] != r['visible'] + int(r['finish'] == 'stop')]
        run['primary'] = group(primary)
        if width == 4:
            run['zero_penalty'] = group([r for r in rows if r['penalty'] == 0])
        result[f'depth{width}'] = run
    return result


if __name__ == '__main__':
    print(json.dumps(summary(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT), indent=2))
