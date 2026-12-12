"""Apply 72 additional independent cases to first and retry solves only."""
import argparse
import json
from pathlib import Path

from quality.repair18 import report, score, single
from quality.repair18.stress import EXTRA

FOLDER = report.ROOT/'replication'


def selected(rows):
    eligible = {r['name'] for r in rows if r['arm'] == 'plain' and not score.visible_pass(r)}
    return [(i, r) for i, r in enumerate(rows) if r['status'] == 'pass'
            and (r['arm'] == 'plain' or r['name'] in eligible)]


def summarize(records):
    if any(len(r['extra']) != len(EXTRA[r['name']]) for r in records):
        raise ValueError('Missing cases')
    by_arm = {}
    for arm in ['plain', 'examples']:
        subset = [r for r in records if r['arm'] == arm]
        failed = [r['name'] for r in subset if set(r['extra']) != {'pass'}]
        by_arm[arm] = dict(checked=len(subset), retained=len(subset)-len(failed), failed=failed)
    return dict(first=by_arm['plain'], new=by_arm['examples'],
                total_after_retry=sum(a['retained'] for a in by_arm.values()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--reviewed', type=Path)
    args = parser.parse_args()
    tasks, jobs, _ = single.design('replication')
    rows = list(map(json.loads, (FOLDER/'grades.jsonl').read_text().splitlines()))
    single.verify(jobs, rows)
    path = FOLDER/'extra.jsonl'
    if args.reviewed:
        replies = list(map(json.loads, (args.reviewed/'answers.private').read_text().splitlines()))
        if len(replies) != len(rows):
            raise ValueError('Missing answers')
        params = {t[0]: t[1] for t in tasks}
        results = []
        for i, row in selected(rows):
            name = row['name']
            if score.digest(replies[i]) != row['answer_sha256']:
                raise ValueError('Mismatched answer')
            src = score.source(name, params[name], replies[i])
            checks = score.grade(name, src, EXTRA[name])
            results.append(dict(name=name, arm=row['arm'], extra=checks))
        with path.open('x') as output:
            for result in results:
                print(json.dumps(result), file=output)
    records = list(map(json.loads, path.read_text().splitlines()))
    if [(r['name'], r['arm']) for _, r in selected(rows)] != [(r['name'], r['arm']) for r in records]:
        raise ValueError('Unexpected task selection')
    print(json.dumps(summarize(records), indent=2))


if __name__ == '__main__':
    main()
