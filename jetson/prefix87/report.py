"""Verify all six complete arms and compare elapsed request times."""
import json
from pathlib import Path
from statistics import median
import sys

from jetson.prefix87.trial import cases


def compare(rows):
    tasks = list(cases())
    if len(rows) != 6 * len(tasks):
        raise ValueError('Incomplete comparison')
    for i, arm in enumerate('ABBAAB'):
        for j, (size, kind, _, _) in enumerate(tasks):
            row = rows[i * len(tasks) + j]
            if (row['index'], row['arm'], row['size'], row['kind']) != (i, arm, size, kind):
                raise ValueError('Wrong comparison order')
            if (not row['ok'] or row['stop'] != 'stop' or row['wall_ms'] <= 0 or
                    row['fresh'] <= 0 or row['cached'] < 0):
                raise ValueError('Check task output and timing')
            reference = rows[j]
            if (row['digest'] != reference['digest'] or row['generated'] != reference['generated']
                    or row['fresh']+row['cached'] != reference['fresh']+reference['cached']):
                raise ValueError('Output or token counts changed')
    for j, (size, kind, _, _) in enumerate(tasks):
        six = rows[j::len(tasks)]
        fields = []
        for arm in 'AB':
            selected = [r for r in six if r['arm'] == arm]
            cached, = set(r['cached'] for r in selected)
            fields.append(f"{cached} cached, {median(r['wall_ms'] for r in selected):.1f} ms")
        yield f"{size} {kind} ({six[0]['cached']+six[0]['fresh']}) · " + ' → '.join(fields)


if __name__ == '__main__':
    print(*compare([json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]),sep='\n')
