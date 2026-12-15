"""Stratify the existing short-task scores without changing any grade."""
from collections import defaultdict, Counter
import json

from quality.distill64 import report
from quality.distill64.bank import CASES


def by_type():
    def read(name):
        return json.loads((report.OUT / (name + '.json')).read_text())

    review = read('review')['direct']
    counts = defaultdict(Counter)
    categories = {c['id']: c['category'] for c in CASES}
    seen = set()
    for split in ('dev', 'confirm'):
        for original, guided, both in zip(*(read(split + suffix)['results']
                                           for suffix in ('', '-reminder', '-both')), strict=True):
            key = original['id']
            if key in seen or key != guided['id'] or key != both['id']:
                raise ValueError('Unpaired results')
            seen.add(key)
            row = counts[categories[key]]
            row['n'] += 1
            for label, saved, arm in [('direct', original, 'direct'),
                                      ('guided_direct', guided, 'direct'),
                                      ('guided_distilled', guided, 'distilled'),
                                      ('guided_both', both, 'both')]:
                row[label] += int(saved['calls'][arm]['grade'] == 'pass')
            for miss in ('delivery', 'content'):
                row[miss] += int(key in review[miss])
    if seen != set(categories):
        raise ValueError('Incomplete bank')
    return counts


if __name__ == '__main__':
    print(json.dumps(by_type(), indent=2, sort_keys=True))
