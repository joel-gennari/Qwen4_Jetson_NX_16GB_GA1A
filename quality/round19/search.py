"""Aggregate local search overhead. No project identifiers or excerpts in output."""
import json
from pathlib import Path
import statistics
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = ('Where are request inputs validated and invalid values rejected?',
             'Where are configuration defaults loaded and overridden?',
             'Where are errors caught and returned to the caller?')


def command(*args, question=''):
    result = subprocess.run([sys.executable, '-B', 'projects.py', *args], cwd=ROOT,
                            input=question + '\n', text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError('Local project command failed')
    return result.stdout


def measure():
    aliases = command('list').splitlines()
    pairs = []
    for alias in aliases:
        for q in QUESTIONS:
            pair = []
            for _ in range(2):
                output = command('bench', alias, question=q)
                pair.append(json.loads(output.split('Search question > ', 1)[1]))
            pairs.append(pair)
    rows = []
    for index in (0, 1):
        first = [p[0][index] for p in pairs]
        again = [p[1][index] for p in pairs]
        rows.append(dict(budget=first[0]['source_budget'], queries=len(first),
                         multiple_excerpts=sum(r['excerpts'] > 1 for r in first),
                         median_first_s=statistics.median(r['search_s'] for r in first),
                         median_repeat_s=statistics.median(r['search_s'] for r in again),
                         total_repeat_s=round(sum(r['search_s'] for r in again), 5)))
    return dict(projects=len(aliases), measurements=rows)


if __name__ == '__main__':
    print(json.dumps(measure(), indent=2))
