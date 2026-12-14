"""Export only aggregate and per-case measurements for the three calculation screens."""
import argparse
import csv
import json
from pathlib import Path

from quality.calculation51 import calculator
from quality.loop51 import compare, fresh
from quality.loop51.campaign import write
from quality.loop51.evidence import load


def screen(root, tasks, arms, budget):
    result = {}
    for arm in arms:
        record = load(root/(arm+'.json'))
        rows = record['rows']
        if ([r['id'] for r in rows] != [k for k, _, _ in tasks] or
                any(r['budget'] != budget or r['cache_n'] or not r['thought']
                    or r['route'] != 'coding' for r in rows)):
            raise ValueError('Unexpected calculation trial')
        result[arm] = dict(solved=record['passed'], total=len(rows),
                           tokens=sum(r['predicted_n'] for r in rows),
                           seconds=round(sum(r['wall_s'] for r in rows), 2),
                           guard=record['guard'],
                           cases={r['id']:{k:r[k] for k in ('selected','assisted','valid','passed','finish')}
                                  for r in rows})
        if sum(r['passed'] for r in rows) != record['passed']:
            raise ValueError('Inconsistent pass count')
    return result


def replay(root):
    replies = [json.loads(line) for line in (root/'tool/answers.private').read_text().splitlines()]
    rows = load(root/'tool.json')['rows']
    examples = compare.examples()
    if len(replies) != len(rows) or len(rows) != len(examples):
        raise ValueError('Incomplete parser replay')
    original, recovered = [], []
    for (key, question, expected), raw, row in zip(examples, replies, rows):
        initial = calculator.run(question, raw, accept_lists=False)
        revised = calculator.run(question, raw)
        if row['id'] != key or row['finish'] != 'stop' or row['passed'] not in (initial == expected, revised == expected):
            raise ValueError('Initial parser mismatch')
        if initial == expected:
            original.append(key)
        if revised == expected:
            recovered.append(key)
    return dict(original_parser=len(original), solved=len(recovered), passed=recovered, additional_calls=0)


def report(work):
    arms = ['direct', 'profile', 'tool']
    result = dict(check=screen(work/'check', compare.examples(), arms, 512),
                  check_parser_replay=replay(work/'check'),
                  fresh=screen(work/'fresh', fresh.tasks(), arms, 512),
                  final=screen(work/'final', compare.challenges(), ['direct','automatic','profile','tool'], 1536))
    peak, low, calls, tokens, seconds, batches = 0, float('inf'), 0, 0, 0, 0
    for name in ('check','fresh','trial','transfer','final'):
        for path in (work/name).rglob('guard.csv'):
            with path.open() as stream:
                samples = list(csv.DictReader(stream))
            peak = max(peak, max(float(r['max_C']) for r in samples))
            low = min(low, min(int(r['available_MiB']) for r in samples))
            batches += 1
            for line in path.with_name('rows.jsonl').read_text().splitlines():
                item = json.loads(line)
                if item['cache_n'] or not item['thought'] or item['route'] != 'coding':
                    raise ValueError('Protocol mismatch')
                calls += 1
                tokens += item['predicted_n']
                seconds += item['wall_s']
    result['campaign'] = dict(calls=calls, batches=batches, max_C=peak, min_MiB=low,
                              tokens=tokens, seconds=round(seconds, 2))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    write(args.output, report(args.work))
