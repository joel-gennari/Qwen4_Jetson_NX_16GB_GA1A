"""Aggregate content-free job measurements from the private run directories."""
import csv
import json
from pathlib import Path
import sys


def summarize(root):
    if (root/'exit').read_text().strip() != '0':
        raise ValueError('Failed guard')
    with (root/'guard.csv').open() as f:
        guard = list(csv.DictReader(f))
    peak = max(float(r['max_C']) for r in guard)
    ram = min(int(r['available_MiB']) for r in guard)
    if peak >= 75 or ram < 1200:
        raise ValueError('Exceeded device limits')
    rows = [json.loads(line) for line in (root/'rows.jsonl').read_text().splitlines()]
    final = rows[-1]['final']
    usage = final['usage']
    if final['status'] != 'complete' or len(usage) != final['attempts']:
        raise ValueError('Review unfinished steps and usage')
    decisions = [row for row in rows if row.get('selection')]
    pairs = [row for row in decisions if len(row['expected']) == 2]
    tokens = sum(r['tokens'] for r in usage)
    seconds = sum(r['generation_ms'] for r in usage)/1000
    return dict(steps=len(final['done']), attempts=final['attempts'],
                generation_tokens=tokens, generation_seconds=round(seconds, 3),
                generation_rate=round(tokens/seconds, 2), worker_elapsed=rows[-1]['elapsed'],
                preview_calls=len(decisions), preview_matches=sum(r['matches'] for r in decisions),
                paired_cases=len(pairs), paired_matches=sum(r['matches'] for r in pairs),
                preview_request_seconds=round(sum(r['selection']['wall_s'] for r in decisions), 3),
                peak_C=peak, minimum_MiB=ram)


if __name__ == '__main__':
    print(json.dumps({key:summarize(Path(sys.argv[1])/key) for key in ('first','fix')}, indent=2))
