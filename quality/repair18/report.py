"""Replay the combined rewrite comparison without executing generated code."""
import argparse
import json
from pathlib import Path
from statistics import median

from quality.repair18 import prompts, rewrite, score

ROOT = Path(__file__).resolve().parents[2]/'results'/'2026-12-12'/'lab-18'


def read(label):
    directory = ROOT/label
    protocol = prompts if label == 'development' else rewrite
    tasks = protocol.bank(label)
    rows = list(map(json.loads, (directory/'grades.jsonl').read_text().splitlines()))
    score.verified(tasks, rows, protocol)
    lengths = {t[0]: len(t[4])+len(t[5]) for t in tasks}
    for row in rows:
        checks = row['checks']
        if checks and len(checks) != lengths[row['name']]:
            raise ValueError('Truncated checks')
        if (row['status'] == 'pass') != (set(checks) == {'pass'}):
            raise ValueError('Incorrect verdict')
    if score.summary(rows) != json.loads((directory/'summary.json').read_text()):
        raise ValueError('Report changed')
    return rows


def compare(rows):
    if len(set(r['name'] for r in rows))*2 != len(rows):
        raise ValueError('Overlapping tasks')
    summary = score.summary(rows)
    recovered = set(summary['retry']['gains'])
    behavioral = sorted(r['name'] for r in rows if r['arm'] == 'plain' and r['name'] in recovered
                        and 'wrong' in r['checks'] and set(r['checks']) <= {'pass', 'wrong'})
    attempts = {r['name']: [r] for r in rows if r['arm'] == 'plain'}
    for r in rows:
        if r['arm'] == 'examples' and not score.visible_pass(attempts[r['name']][0]):
            attempts[r['name']].append(r)
    flagged = sorted(n for n, pair in attempts.items() if not score.visible_pass(pair[-1]))
    medians = {}
    for mode, limit in [('plain', 1), ('retry', 2)]:
        medians[mode] = round(median(sum(r['wall_s'] + r['grade_s'] for r in pair[:limit])
                                     for pair in attempts.values()), 4)
    return dict(summary=summary, behavioral_candidates=behavioral, review_required=flagged,
                median_seconds_including_grading=medians,
                meets_numeric_gate=score.qualifies(summary, 'retry') and len(behavioral) >= 2)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('labels', nargs='+')
    args = parser.parse_args()
    print(json.dumps(compare([row for label in args.labels for row in read(label)]), indent=2))
