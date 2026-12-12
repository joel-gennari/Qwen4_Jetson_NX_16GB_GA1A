"""Check new synthetic records and pool decoding time, keeping each comparison separate."""
import csv
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

from . import edit_trial, trial


def load(folder, phase):
    records = (folder / (phase + '.jsonl')).read_text().splitlines()
    probe = json.loads(records[0])
    if (not all(probe[k] for k in ('default_high', 'distinct_controls', 'low_differs'))
            or probe['presence_penalty'] != 1.5 or probe['context'] != 32768):
        raise ValueError('Unqualified probe')
    edits = '_' in phase
    schedule = (edit_trial.schedule(*phase.split('_')) if edits else
                ((name, trial.INSTRUCTION + trial.TASKS[name], arm)
                 for name, arm in trial.schedule(phase)))
    if phase == 'format' and len(records) < 1 + 2 * len(trial.TASKS):
        last = json.loads(records[-1])
        if last.get('arm') != 'full_grammar' or (last['observed'] and last['valid']):
            raise ValueError('Unexpected partial grammar run')
        schedule = list(schedule)[:len(records)-1]
    arms = {}
    for line, (name, text, arm) in zip(records[1:], schedule, strict=True):
        row = json.loads(line)
        if (row['task'], row['arm'], row['sha256']) != (name, arm, hashlib.sha256(text.encode()).hexdigest()):
            raise ValueError('Wrong trial order or prompt')
        if row['finish'] not in ('length', 'stop') or not (0 < row['generated'] <= 3072
                and row['generation_ms'] > 0 and row['wall_s'] > 0 and row['cached'] in (0, None)):
            raise ValueError('Check completion metrics')
        if not edits:
            patch = row['patch']
            if row['solved'] != (patch == trial.KEY[name]) or (patch is not None and
                    (row['finish'] != 'stop' or not row['valid'] or len(patch) != 3)):
                raise ValueError('Check patch score')
        arms.setdefault(arm, []).append(row)
    return arms


def summarize(rows):
    edits = 'matched' in rows[0]
    tokens = sum(row['generated'] for row in rows)
    wall = [row['wall_s'] for row in rows]
    stats = dict(n=len(rows), matches=sum(row['matched' if edits else 'solved'] for row in rows),
                 invalid=sum(not row['valid'] for row in rows),
                 cutoffs=sum(row['finish'] == 'length' for row in rows),
                 signal_mismatch=sum(row['observed'] == row['arm'].startswith('off') for row in rows),
                 failed=sum(row['failed'] or 0 for row in rows),
                 unscored=sum(row['unscored'] if edits else 3 * (row['patch'] is None) for row in rows),
                 tokens=tokens, tps=round(tokens * 1000 / sum(row['generation_ms'] for row in rows), 2),
                 wall_s=round(sum(wall), 3), median_s=median(wall), worst_s=max(wall),
                 first_s=[row['first_s'] for row in rows])
    if edits:
        stats.update(review=sum(row['review'] for row in rows), loops=sum(row['loop'] for row in rows),
                     max_word_count=max(row['max_word_count'] for row in rows),
                     passed=sum(row['passed'] for row in rows))
    return stats


def main(folder):
    for path in sorted(folder.glob('*.csv')):
        with path.open() as f:
            samples = list(csv.DictReader(f))
        peak = max(float(row['max_C']) for row in samples)
        free = min(int(row['available_MiB']) for row in samples)
        if peak >= 75 or free < 1200:
            raise ValueError('Check telemetry')
        if path.stem == 'probe':
            continue
        for arm, rows in load(folder, path.stem).items():
            print(json.dumps(dict(phase=path.stem, arm=arm, peak_C=peak, free_MiB=free, **summarize(rows))))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
