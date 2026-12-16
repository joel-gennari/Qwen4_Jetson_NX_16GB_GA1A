"""Validate pairs and report end-to-end revision time separately from initial drafting."""

import json
from pathlib import Path

ROOT = Path('results/2026-12-16/lab-92')


def pairs(rows):
    expected = [('python', 'AB'), ('javascript', 'BA'), ('css', 'AB'), ('functions', 'BA')]
    if len(rows) != 2 * len(expected):
        raise ValueError('Incomplete trial')
    for i, (name, order) in enumerate(expected):
        pair = rows[2 * i : 2 * i + 2]
        for r, arm in zip(pair, order):
            if (
                r['case'] != name
                or r['arm'] != arm
                or r['lines'] < 201
                or not 0 <= r['release_ms'] <= r['wall_ms']
                or not 1 <= len(r['calls']) <= 2
                or not r['source_ms'] > 0
            ):
                raise ValueError('Invalid trial record')
            kept = r.get('kept', 0)
            if (
                not 0 <= kept <= r['lines']
                or (kept and (arm == 'A' or not r['eligible'] or not r['ok'] or r['fallback']))
                or (r['ok'] and ('digest' not in r or r.get('cutoff')))
            ):
                raise ValueError('Invalid retention')
        a, b = sorted(pair, key=lambda row: row['arm'])
        if a['source_hash'] != b['source_hash']:
            raise ValueError('Different interrupted drafts')
        yield a, b


def main():
    rows = [
        json.loads(line)
        for name in ('owner', 'package', 'middle')
        for line in (ROOT / (name + '.jsonl')).read_text().splitlines()
    ]
    for a, b in pairs(rows):
        print(a['case'], 'matching outputs', a['ok'] and b['ok'] and a['digest'] == b['digest'])
        for r in (a, b):
            print(
                r['arm'],
                'passed' if r['ok'] else 'cutoff' if r.get('cutoff') else 'failed',
                'tokens',
                sum(c['completion_tokens'] for c in r['calls']),
                'lines kept',
                r.get('kept', 0),
                'wall ms',
                r['wall_ms'],
            )


if __name__ == '__main__':
    main()
