"""Check the replay ledger and separate response latency, coverage and edit costs."""
from collections import defaultdict
import json
from pathlib import Path
from statistics import median
import sys

from jetson.typing89 import replay, snapshot, suffix


def compare(rows):
    sections = defaultdict(list)
    for r in rows:
        sections[r['section']].append(r)
    cases = dict(schedule=[x[1] for x in replay.CASES], prefix=[x[-2] for x in suffix.EDITS],
                 boundary=[x[-2] for x in suffix.EDITS], snapshot=list(snapshot.SCENES),
                 fresh=[x[-2] for x in suffix.FRESH])
    if set(sections) != set(cases):
        raise ValueError('Missing or unexpected trial')
    for label, group in sections.items():
        indices = [1,2,5] if label == 'boundary' else list(range(6))
        if [r['index'] for r in group] != indices:
            raise ValueError('Unexpected order')
        for r in group:
            i = r['index']
            if r['arm'] != replay.ORDER[i] or r.get('scene',r.get('target')) != cases[label][i//2]:
                raise ValueError('Unmatched case')
            if label == 'snapshot':
                if not r['generated_source'] or not 0 <= r['saved'] < r['chars']:
                    raise ValueError('Check source and replacement')
                if not 0 <= r['decision_ms'] <= r['total_ms']:
                    raise ValueError('Invalid cost')
            elif (r['pause'] != (100,350,750)[i//2] or not 0 <= r['cached'] < r['prompt']
                  or not 0 <= r['shared_chars'] <= r['original_chars']
                  or not 0 < r['first_ms'] <= r['done_ms']):
                raise ValueError('Check latency or reuse')
        for arm in ('A','B'):
            subset = [r for r in group if r['arm'] == arm]
            if not subset:
                continue
            if label == 'snapshot':
                print(label, arm, 'total ms', sum(r['total_ms'] for r in subset),
                      'structural passes', sum(r['ok'] for r in subset))
                continue
            print(label, arm, 'median ms', median(r['first_ms'] for r in subset),
                  'title and SVG', sum(r['title'] and r['svg'] and not r['stale'] for r in subset),
                  'shape counts', [r['shapes'] for r in subset])


if __name__ == '__main__':
    compare([json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()])
