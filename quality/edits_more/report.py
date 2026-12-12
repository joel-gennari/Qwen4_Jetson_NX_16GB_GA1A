"""Verify both passes against the staged schedule, then compare exact edit matches."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from quality.effort.summarize import summarize
from .prepare import prepare


def schedule(reverse):
    # Run the client in isolation so it loads the staged development cases.
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / 'client'
        prepare(dest)
        code = """import sys, json
sys.path.insert(0, '.')
from effort.edit_trial import schedule
print(json.dumps(list(schedule('dev', 'effort', reverse=sys.argv[1]=='reverse'))))
"""
        return json.loads(subprocess.check_output([sys.executable, '-I', '-B', '-c', code,
                                                  'reverse' if reverse else 'first'], cwd=dest))


def check(folder, reverse):
    with (folder/'dev_effort.csv').open() as f:
        samples = list(csv.DictReader(f))
    peak = max(float(row['max_C']) for row in samples)
    free = min(int(row['available_MiB']) for row in samples)
    if peak >= 75 or free < 1200 or (folder/'dev_effort.exit').read_text().strip() != '0':
        raise ValueError('Check guard or client exit')
    records = (folder/'dev_effort.jsonl').read_text().splitlines()
    probe = json.loads(records[0])
    if (not all(probe[k] for k in ('default_high', 'distinct_controls', 'low_differs'))
            or probe['presence_penalty'] != 1.5 or probe['context'] != 32768):
        raise ValueError('Unexpected probe')
    arms = {'high': [], 'low': []}
    for line, (name, prompt, arm) in zip(records[1:], schedule(reverse), strict=True):
        row = json.loads(line)
        if (row['task'], row['sha256'], row['arm']) != (name, hashlib.sha256(prompt.encode()).hexdigest(), arm):
            raise ValueError('Check prompt, order and arm')
        if (row['cached'] != 0 or row['finish'] not in ('length', 'stop') or
                not (0 < row['generated'] <= 3072 and row['generation_ms'] > 0 and row['wall_s'] > 0)):
            raise ValueError('Unexpected cache or completion')
        arms[arm].append(row)
    results = {arm: summarize(rows) for arm, rows in arms.items()}
    high, low = results['high'], results['low']
    missed = [a['task'] for a, b in zip(arms['high'], arms['low'], strict=True)
              if a['matched'] and not b['matched']]
    saving = 1 - low['wall_s'] / high['wall_s']
    passed = (not missed and saving >= .2 and not high['review'] and not low['review']
              and all(low[k] <= high[k] for k in ('invalid', 'cutoffs', 'signal_mismatch', 'loops')))
    return dict(order='reverse' if reverse else 'first', peak_C=peak, free_MiB=free, **results,
                missed=missed, saving_pct=round(100*saving, 2), passed=passed)


if __name__ == '__main__':
    for name in sys.argv[1:]:
        path = Path(name)
        if path.name not in ('first', 'reverse'):
            raise SystemExit('Supply the first or reverse directory')
        print(json.dumps(check(path, path.name == 'reverse')))
