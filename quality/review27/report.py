"""Replay public scores only. Always charge the initial request and any review."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

from quality.review27.prepare import BANK, SHORT, originals
from quality.review27.replicate import FRESH

ROOT = Path('results/2026-12-13/lab-27')


def verify(run, expected):
    rows = run['rows']
    if not (0 < run['max_C'] < 75 and run['min_MiB'] >= 1200 and
            run['samples'] >= sum(r['wall_s'] for r in rows)):
        raise ValueError('Guard')
    if [(r['name'], r['first_budget'], r['budget']) for r in rows] != expected:
        raise ValueError('Incomplete or reordered comparisons')
    for r in rows:
        if (r['cached'] or r['route'] != 'edits' or r['observed'] != bool(r['budget'])
                or r['finish'] not in ('stop', 'length') or r['prompt_tokens'] <= 0
                or not 0 < r['tokens'] <= (1536 if r['budget'] else 128)
                or not 0 < r['generation_ms'] <= 1000*r['wall_s'] <= 180000
                or not 0 <= r['accepted'] <= r['proposed'] or not r['proposed']):
            raise ValueError('Request controls')
        if (r['status'] not in ('pass', 'wrong', 'format', 'cutoff') or r['grade_s'] <= 0
                or (r['finish'] == 'length') != (r['status'] == 'cutoff')
                or len(r['checks']) != (0 if r['status'] in ('format', 'cutoff') else 82)
                or (r['status'] == 'pass') != (set(r['checks']) == {'pass'})):
            raise ValueError('Grade or coverage')
    return rows


def totals(first, second=None):
    final = second if second is not None else first
    calls = first + (second or [])
    solved = sum(r['status'] == 'pass' for r in final)
    generated = sum(r['tokens'] for r in calls)
    duration = sum(r['generation_ms'] for r in calls)/1000
    wall = sum(r['wall_s'] for r in calls)
    total = wall + sum(r['grade_s'] for r in calls)
    false = [r['name'] for r in final if r['checks'][:2] == ['pass']*2 and r['status'] != 'pass']
    report = dict(requests=len(calls), solved=solved, final_status=dict(Counter(r['status'] for r in final)),
                  hidden_failures=false, request_s=round(wall, 4), request_grade_s=round(total, 4),
                  solves_hour=round(3600*solved/total, 2), tokens=generated,
                  generation_s=round(duration, 5), tokens_s=round(generated/duration, 2),
                  median_final_first_text_s=round(median(r['first_s'] for r in final if r['first_s']), 4),
                  accepted=sum(r['accepted'] for r in calls), proposed=sum(r['proposed'] for r in calls))
    if second is not None:
        changed, unchanged_errors, gains, losses = [], [], [], []
        correct_rewrites = []
        incomplete = []
        hidden_fixes = []
        for a, b in zip(first, second, strict=True):
            name = a['name']
            if (name, a['budget']) != (b['name'], b['first_budget']):
                raise ValueError('Wrong original')
            if a['answer_sha256'] != b['answer_sha256']:
                changed.append(name)
                if a['status'] == 'pass':
                    correct_rewrites.append(name)
            elif a['status'] != 'pass':
                unchanged_errors.append(name)
            if a['status'] != 'pass' and b['status'] == 'pass':
                gains.append(name)
                if a['checks'][:2] == ['pass']*2:
                    hidden_fixes.append(name)
            elif a['status'] == 'pass' and b['status'] != 'pass':
                losses.append(name)
            if a['finish'] == 'length':
                incomplete.append(name)
        report.update(gains=gains, losses=losses, changed=changed, unchanged_errors=unchanged_errors,
                      correct_rewrites=correct_rewrites, hidden_fixes=hidden_fixes,
                      initial_cutoffs=incomplete, gains_on_completed=[n for n in gains if n not in incomplete])
    return report


def match_prompts(off, short):
    for row in short:
        corresponding = off[row['name'], row['first_budget']]
        if row['prompt_sha256'] != corresponding['prompt_sha256']:
            raise ValueError('Different review prompt')


def summary(root):
    refs = originals()
    off = verify(json.loads((root/'off.json').read_text()),
                 [(n, 0, 0) for n in BANK] + [(n, 512, 0) for n in SHORT])
    short = verify(json.loads((root/'short.json').read_text()), [(n, 0, 512) for n in SHORT])
    reviews = {(r['name'], r['first_budget']): r for r in off}
    match_prompts(reviews, short)
    first = [refs[n, 0] for n in BANK]
    matched = [refs[n, 0] for n in SHORT]
    extra = [refs[n, 512] for n in SHORT]
    result = dict(development=dict(off=totals(first), off_review=totals(first, off[:len(BANK)])),
                  matched=dict(off=totals(matched), short=totals(extra),
                               off_review=totals(matched, [reviews[n, 0] for n in SHORT]),
                               short_review=totals(matched, short),
                               short_then_off=totals(extra, [reviews[n, 512] for n in SHORT])))
    if result['matched']['short_review']['gains'] and not result['matched']['short_review']['losses']:
        more = verify(json.loads((root/'extend.json').read_text()),
                      [(n, 0, 512) for n in BANK if n not in SHORT])
        match_prompts(reviews, more)
        by_name = {r['name']: r for r in short+more}
        result['development']['short_review'] = totals(first, [by_name[n] for n in BANK])
    expected = [(n, 0, 0) for n in FRESH]
    baseline = verify(json.loads((root/'first.json').read_text()), expected)
    repeat = verify(json.loads((root/'repeat.json').read_text()), expected)
    result['independent'] = dict(off=totals(baseline), off_review=totals(baseline, repeat))
    arm = result['development'].get('short_review')
    if arm and len(arm['gains']) > len(arm['losses']):
        short_repeat = verify(json.loads((root/'repeat_short.json').read_text()), [(n, 0, 512) for n in FRESH])
        match_prompts({(r['name'], 0): r for r in repeat}, short_repeat)
        result['independent']['short_review'] = totals(baseline, short_repeat)
    return result


if __name__ == '__main__':
    print(json.dumps(summary(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT), indent=2))
