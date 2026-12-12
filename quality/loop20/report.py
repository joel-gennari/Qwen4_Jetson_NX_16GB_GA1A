"""Replay aggregate metrics. --reviewed grades a private, manually reviewed run once."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from quality.loop20.cases import TASKS
from quality.loop20.trial import digest, jobs
from quality.round19.evaluate import assess
from quality.round19.prepare import public, read

ORDER = ('01', '02', '03', '12', '13', '11', '23', '21', '22')


def grade_run(directory):
    rows = []
    if (directory/'exit').read_text().strip() != '0':
        raise ValueError('Incomplete trial')
    for pair in ORDER:
        if (directory/(pair+'.exit')).read_text().strip() != '0':
            raise ValueError('Incomplete block')
        data = read(directory/(pair+'.jsonl'))
        answers = read(directory/(pair+'.private'))
        if len(data) != 4 or len(answers) != 4:
            raise ValueError('Expected four replies')
        with (directory/(pair+'.csv')).open() as f:
            samples = list(csv.DictReader(f))
        peak = max(float(s['max_C']) for s in samples)
        available = min(int(s['available_MiB']) for s in samples)
        if available < 1200 or peak >= 75:
            raise ValueError('Guard violation')
        for i, (row, answer) in enumerate(zip(data, answers)):
            task = TASKS[int(pair[0])*4+i]
            if row['name'] != task[0] or pair != str(row['block'])+str(row['passes']):
                raise ValueError('Unexpected task')
            result, _ = assess('loop', task, dict(row, arm='rewrite'), answer)
            rows.append(dict(result, peak_C=peak, min_MiB=available))
    return rows


def report(rows):
    prompts = dict(jobs())
    expected = [(k, int(p[0]), int(p[1])) for p in ORDER
                for k in list(prompts)[int(p[0])*4:int(p[0])*4+4]]
    if [(r['name'], r['block'], r['passes']) for r in rows] != expected:
        raise ValueError('Unpaired or incomplete bank')
    for r in rows:
        body = prompts[r['name']]
        if (r['prompt_sha256'] != digest(body['messages'][0]['content'])
                or r['cached'] != 0 or r['finish'] not in ('stop', 'length')
                or not 0 < r['tokens'] <= body['max_tokens']
                or not 0 < r['wall_s'] <= 90 or r['generation_ms'] <= 0):
            raise ValueError('Request mismatch')
    summary = {}
    for n in (1, 2, 3):
        batch = [r for r in rows if r['passes'] == n]
        results = {r['name']: r['results'][0] for r in batch}
        solved = {k for k, v in results.items() if v['status'] == 'pass'}
        if n == 1:
            stock = solved
            lengths = [r['prompt_tokens'] for r in batch]
        if lengths != [r['prompt_tokens'] for r in batch]:
            raise ValueError('Unmatched prompts')
        requests = sum(r['wall_s'] for r in batch)
        grading = sum(r['grade_s'] for r in batch)
        tokens = sum(r['tokens'] for r in batch)
        summary[str(n)] = dict(
            solves=len(solved), gained=sorted(solved-stock), lost=sorted(stock-solved),
            outcomes=dict(Counter(v['status'] for v in results.values())),
            false_passes=[k for k,v in results.items() if public(v) and k not in solved],
            passed_checks=sum(v['checks'].count('pass') for v in results.values()),
            cutoffs=sum(r['finish']=='length' for r in batch),
            tokens=tokens, tokens_s=round(1000*tokens/sum(r['generation_ms'] for r in batch), 2),
            requests_s=round(requests, 3), grading_s=round(grading, 3),
            total_s=round(requests+grading, 3), solves_hour=round(3600*len(solved)/(requests+grading), 2),
            peak_C=max(r['peak_C'] for r in batch), min_MiB=min(r['min_MiB'] for r in batch))
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('grades', type=Path)
    parser.add_argument('--reviewed', type=Path, help='Private trial directory after manual review')
    args = parser.parse_args()
    if args.reviewed:
        rows = grade_run(args.reviewed)
        report(rows)
        with args.grades.open('x') as f:
            for row in rows:
                print(json.dumps(row), file=f)
    print(json.dumps(report(read(args.grades)), indent=2))
