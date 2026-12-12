"""Grade reviewed synthetic repairs on the Mac. Keep answers and token IDs private."""
from itertools import zip_longest
import json
from pathlib import Path
import sys

from quality.direct25.grade import collect
from quality.direct25.prepare import read


def first(a, b):
    return next((i for i, pair in enumerate(zip_longest(a, b), 1) if pair[0] != pair[1]), None)


def grade(private, references=('direct', 'coding')):
    data = collect(private, None)
    rows = data['rows']
    tokens = read(private/'tokens.private')
    groups = {}
    for r, ids in zip(rows, tokens, strict=True):
        if len(ids) != r['visible'] or any(type(i) != int for i in ids):
            raise ValueError('Tokenization mismatch')
        groups.setdefault((r['penalty'], r['name']), {})[r['mode']] = ids
    for row, ids in zip(rows, tokens):
        group = groups[row['penalty'], row['name']]
        for ref in references:
            row['first_vs_' + ref] = first(ids, group[ref])
        checks = row.pop('checks')
        row['passed'] = checks.count('pass')
        row['checked'] = len(checks)
    return data


if __name__ == '__main__':
    result = grade(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as out:
        print(json.dumps(result, indent=2), file=out)
