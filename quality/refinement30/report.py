"""Recompute paired outcomes from public hashes, measurements and inspected verdicts."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

from quality.refinement30.prepare import ARMS, RAW, digest, preparation, solving

OUT = Path('results/2026-12-13/lab-30')
LABELS = ('dropped', 'changed', 'invented', 'leakage', 'format')


def verify(run, jobs, prep):
    if not (run['samples'] > 0 and 0 < run['max_C'] < 75 and run['min_MiB'] >= 1200):
        raise ValueError('Check telemetry')
    for row, (name, arm, data) in zip(run['rows'], jobs, strict=True):
        if (row['name'], row['arm']) != (name, arm):
            raise ValueError('Unexpected order')
        if prep or arm in ('raw', 'edited'):
            if row['prompt_sha256'] != digest(data['messages'][0]['content']):
                raise ValueError('Changed prompt')
        if not (row['budget'] == row['cached'] == 0 and row['observed'] is False and
                row['route'] == 'edits' and 0 <= row['accepted'] <= row['proposed'] and
                row['proposed'] > 0 and row['finish'] in ('stop', 'length') and
                0 < row['tokens'] <= data['max_tokens'] and row['generation_ms'] > 0 and
                0 < row['first_s'] <= row['wall_s']):
            raise ValueError('Check inference controls')
        if prep:
            continue
        if (row['status'] == 'cutoff') != (row['finish'] == 'length'):
            raise ValueError('Inconsistent cutoff')
        if row['status'] not in ('pass', 'wrong', 'format', 'cutoff', 'unsupported', 'signature',
                                 'parse', 'timeout', 'resource-limit') or row['grade_s'] < 0:
            raise ValueError('Check grade')
        if row['status'] in ('format', 'cutoff'):
            if row['checks']:
                raise ValueError('Unscorable answer has grades')
        elif len(row['checks']) != 82 or (row['status'] == 'pass') != (set(row['checks']) == {'pass'}):
            raise ValueError('Inconsistent functional results')


def report(data, fidelity):
    jobs = preparation()
    verify(data['prep'], jobs, True)
    # Only the private grader can reconstruct the exact generated descriptions.
    verify(data['solve'], solving({(n, a): '' for n, a, _ in jobs}), False)
    stages = data['prep']['rows']
    finishes = data['solve']['rows']
    notes = {(r['name'], r['arm']): r for r in stages}
    if set(notes) != {(name, arm) for arm, tasks in fidelity.items() for name in tasks}:
        raise ValueError('Unmatched fidelity assessment')
    for arm, tasks in fidelity.items():
        for tags in tasks.values():
            if not set(tags) <= set(LABELS) or len(tags) != len(set(tags)):
                raise ValueError('Unknown or duplicate label')
    baseline = {r['name']: r for r in finishes if r['arm'] == 'raw'}
    original = {n for n in RAW if baseline[n]['status'] == 'pass'}
    result = {}
    for arm in ARMS:
        prep = [r for r in stages if r['arm'] == arm]
        solve = [r for r in finishes if r['arm'] == arm]
        calls = prep + solve
        wins = {r['name'] for r in solve if r['status'] == 'pass'}
        prep_s = sum(r['wall_s'] for r in prep)
        solve_s = sum(r['wall_s'] for r in solve)
        grade_s = sum(r['grade_s'] for r in solve)
        total = prep_s + solve_s + grade_s
        tokens = sum(r['tokens'] for r in calls)
        first = [r['first_s'] + notes.get((r['name'], arm), {}).get('wall_s', 0) for r in solve]
        errors = fidelity.get(arm, {})
        result[arm] = dict(
            solved=sorted(wins), gains=sorted(wins-original), losses=sorted(original-wins),
            final_status=dict(Counter(r['status'] for r in solve)),
            different_answers=sum(r['answer_sha256'] != baseline[r['name']]['answer_sha256'] for r in solve),
            prep_cutoffs=sum(r['finish'] == 'length' for r in prep),
            fidelity={label: sum(label in tags for tags in errors.values()) for label in LABELS} if prep else None,
            requests=len(calls), prep_s=round(prep_s, 5), answer_s=round(solve_s, 5),
            grading_s=round(grade_s, 6), total_s=round(total, 5),
            median_first_s=round(median(first), 5),
            median_prompt_tokens=median(r['prompt_tokens'] for r in solve),
            tokens=tokens, tokens_per_s=round(1000*tokens/sum(r['generation_ms'] for r in calls), 2),
            fixes_per_hour=round(3600*len(wins)/total, 2))
    raw = result['raw']
    for arm in ('rewrite', 'checklist'):
        candidate = result[arm]
        candidate['advance'] = (
            len(candidate['gains']) >= 2 and not candidate['losses']
            and not any(candidate['fidelity'].values()) and not candidate['prep_cutoffs']
            and all(candidate['final_status'].get(code, 0) <= raw['final_status'].get(code, 0)
                    for code in ('format', 'cutoff'))
            and candidate['fixes_per_hour'] >= raw['fixes_per_hour'])
    return result


if __name__ == '__main__':
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    print(json.dumps(report(json.loads((folder/'run.json').read_text()),
                            json.loads((folder/'fidelity.json').read_text())), indent=2))
