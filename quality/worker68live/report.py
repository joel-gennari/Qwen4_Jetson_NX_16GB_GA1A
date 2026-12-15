"""Recompute observed generation rates independently of worker wall time."""
from pathlib import Path
import json

OUT = Path('results/2026-12-15/lab-68')


def report():
    records = {key: json.loads((OUT/(key+'.json')).read_text()) for key in ('probe', 'project', 'pairs')}
    rows = records['pairs']['measurements']
    if [(r['kind'], r['thinking']) for r in rows] != [
            ('py', 256), ('py', 0), ('json', 0), ('json', 256), ('md', 256), ('md', 0)]:
        raise ValueError('Incomplete or reordered pairs')
    summary = {}
    for budget in (256, 0):
        subset = [r for r in rows if r['thinking'] == budget]
        measured = [r for r in subset if r.get('tokens') and r.get('generation_ms')]
        tokens = sum(r['tokens'] for r in measured)
        seconds = sum(r['generation_ms'] for r in measured) / 1000
        elapsed = sum(r['wall_s'] for r in subset)
        summary[str(budget)] = dict(
            verified=sum(r['complete'] for r in subset), attempts=sum(r['attempts'] for r in subset),
            timed_calls=len(measured), generated=tokens, generation_s=round(seconds, 5),
            wall_s=round(elapsed, 4), generation_tps=round(tokens/seconds, 2) if seconds else None,
            tokens_per_wall_s=round(tokens/elapsed, 2) if len(measured) == 3 else None)
    return dict(pairs=summary, max_C=max(d['guard']['max_C'] for d in records.values()),
                min_MiB=min(d['guard']['min_MiB'] for d in records.values()))


if __name__ == '__main__':
    print(json.dumps(report(), indent=2))
