"""Prepare public jobs and grade manually reviewed single-line trial replies."""
import argparse
import json
from pathlib import Path

from quality.repair18 import report, rewrite, score


def design(label):
    if label == 'replication':
        tasks = rewrite.bank(label)
        return tasks, list(rewrite.requests(tasks)), []
    if label != 'line':
        raise ValueError('Unknown bank')
    groups = ['confirmation', 'complexity']
    tasks = [t for group in groups for t in rewrite.bank(group)]
    first = [r for group in groups for r in report.read(group) if r['arm'] == 'plain']
    needed = {r['name'] for r in first if not score.visible_pass(r)}
    jobs = [j for j in rewrite.requests(tasks) if j['arm'] == 'examples' and j['name'] in needed]
    return tasks, jobs, first


def verify(jobs, rows):
    if len(rows) != len(jobs):
        raise ValueError('Incomplete replies')
    for job, r in zip(jobs, rows):
        if not (job['name'] == r['name'] and job['arm'] == r['arm']
                and r['prompt_sha256'] == score.digest(job['text'])
                and r['newline_stop'] == (r['arm'] == 'examples')
                and r['route'] == 'edits' and not r['cached'] and not r['observed']
                and r['finish'] in ('stop', 'length') and 0 < r['wall_s'] <= 90
                and 0 <= r['tokens'] <= 128):
            raise ValueError('Invalid record')


def replay(label, rows):
    tasks, jobs, first = design(label)
    verify(jobs, rows)
    if not first:
        return report.compare(rows)
    # No counterfactual second answers for first-pass successes. Only report
    # the actual plain and conditional paths, with every scheduled retry.
    by_name = {r['name']: r for r in rows}
    pairs = []
    for r in first:
        pairs.extend([r, by_name[r['name']] if not score.visible_pass(r) else dict(r, arm='examples')])
    result = report.compare(pairs)
    del result['summary']['examples']
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('label', choices=['line', 'replication'])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--prepare', type=Path)
    mode.add_argument('--reviewed', type=Path)
    args = parser.parse_args()
    tasks, jobs, first = design(args.label)
    if args.prepare:
        with args.prepare.open('x') as output:
            for job in jobs:
                print(json.dumps(job), file=output)
        return
    path = report.ROOT/args.label/'grades.jsonl'
    if args.reviewed:
        probe, *rows = map(json.loads, (args.reviewed/'rows.jsonl').read_text().splitlines())
        if probe['context'] != 32768 or probe['presence_penalty'] != 1.5 or not probe['distinct_controls']:
            raise ValueError('Unexpected profile')
        verify(jobs, rows)
        answers = list(map(json.loads, (args.reviewed/'answers.private').read_text().splitlines()))
        if len(answers) != len(rows):
            raise ValueError('Incomplete answers')
        by_name = {t[0]: t for t in tasks}
        grades = [score.evaluate(by_name[r['name']], r, a) for r, a in zip(rows, answers)]
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('x') as output:
            for result in grades:
                print(json.dumps(result), file=output)
    print(json.dumps(replay(args.label, list(map(json.loads, path.read_text().splitlines()))), indent=2))


if __name__ == '__main__':
    main()
