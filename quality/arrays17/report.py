"""Replay only strict, complete, matched trials. No model code execution."""
import csv
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

from quality.arrays17.cases import CASES
from quality.arrays17.run import schedule


def outcome(row, expected):
    if row['finish'] == 'length':
        return 'cutoff'
    values = row['values']
    if type(values) is not list or any(type(n) is not int for n in values):
        return 'format'
    return 'solved' if values == expected else 'wrong'


def summary(rows, order=None):
    order = list(schedule()) if order is None else list(order)
    expected = {name: truth for name, _, _, truth in CASES}
    if len(rows) != 2 * len(expected) or len(order) != len(rows):
        raise ValueError('Incomplete run')
    arms = {}
    for row, (name, cat, prompt, arm) in zip(rows, order):
        if ((row['task'], row['category'], row['arm']) != (name, cat, arm)
                or row['prompt_sha256'] != hashlib.sha256(prompt.encode()).hexdigest()
                or row['cached'] != 0 or row['finish'] not in ('stop', 'length')
                or row['wall_s'] <= 0 or row['wall_s'] > 90 or row['generated'] <= 0
                or row['generation_ms'] <= 0 or row['generated'] > 3072
                or row['route'] != 'coding'):
            raise ValueError('Invalid trial data for ' + name)
        data = arms.setdefault(arm, {})
        if name in data:
            raise ValueError('Duplicate task')
        data[name] = row
    if len(arms) != 2:
        raise ValueError('Expected two arms')
    stats = {}
    for arm, data in arms.items():
        times = [r['wall_s'] for r in data.values()]
        labels = {k: outcome(r, expected[k]) for k, r in data.items()}
        counts = {label: [k for k, v in labels.items() if v == label]
                  for label in ('solved', 'wrong', 'format', 'cutoff')}
        n = len(counts['solved'])
        tokens = sum(r['generated'] for r in data.values())
        stats[arm] = dict(solves=n, **counts, wall_s=round(sum(times), 4),
                          median_s=round(median(times), 4), worst_s=max(times),
                          solves_per_hour=round(3600 * n / sum(times), 2),
                          reasoning_signals=sum(r['observed'] for r in data.values()),
                          generated=tokens,
                          tokens_per_s=round(tokens * 1000 / sum(r['generation_ms'] for r in data.values()), 2),
                          by_category={cat: sum(data[k]['category'] == cat for k in counts['solved'])
                                       for cat in sorted({c for _, c, *_ in CASES})})
    a, b = stats.values()
    wins = sorted(set(b['solved']) - set(a['solved']))
    losses = sorted(set(a['solved']) - set(b['solved']))
    gates = dict(gain=b['solves'] >= a['solves'] + 2, retained=not losses,
                 format=len(b['format']) <= len(a['format']), cutoff=len(b['cutoff']) <= len(a['cutoff']),
                 rate=b['solves_per_hour'] > a['solves_per_hour'])
    return dict(arms=stats, wins=wins, losses=losses, gates=gates, advance=all(gates.values()))


def report(out, order=None):
    if (out/'exit').read_text().strip() != '0':
        raise ValueError('Failed run')
    probe, *rows = map(json.loads, (out/'rows.jsonl').read_text().splitlines())
    if not (probe['distinct_controls'] and probe['default_high'] and probe['low_differs']
            and probe['presence_penalty'] == 1.5 and probe['context'] == 32768):
        raise ValueError('Unexpected probe')
    with (out/'guard.csv').open() as f:
        samples = list(csv.DictReader(f))
    peak = max(float(r['max_C']) for r in samples)
    available = min(int(r['available_MiB']) for r in samples)
    if peak >= 75 or available < 1200:
        raise ValueError('Guard threshold')
    return dict(peak_C=peak, min_available_MiB=available, **summary(rows, order))


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])), indent=2))
