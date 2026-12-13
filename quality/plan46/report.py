"""Replay from non-executable measurements only."""
import json
from math import comb
from pathlib import Path
import sys

from quality.decomp45.report import summary
from .tasks import TASKS


def paired(base, candidate):
    gains, losses = sorted(candidate-base), sorted(base-candidate)
    n = len(gains)+len(losses)
    tail = sum(comb(n,i) for i in range(min(len(gains),len(losses))+1))
    return dict(gains=gains, losses=losses, p_two_sided=min(1, 2*tail/2**n))


def report(data):
    arms = summary(data)
    passed = {}
    expected = {t['id'] for t in TASKS}
    if set(arms) != {'A','C','F','G','J','K','A2','C2','Opus'}:
        raise ValueError('Missing workflow')
    for arm, counts in arms.items():
        rows = [r for r in data['rows'] if r['arm']==arm]
        if {r['id'] for r in rows} != expected or counts['checks'] != len(expected)*84:
            raise ValueError('Incomplete bank')
        passed[arm] = {r['id'] for r in rows if r['status']=='pass'}
        counts['with_code_extraction'] = sum(r.get('code_only', r)['status']=='pass' for r in rows)
        if arm == 'Opus':
            counts['fixes_per_hour'] = None
    pairs = [('A','C'), ('F','C'), ('G','C'), ('A','F'), ('F','G'), ('A','A2'),
             ('C','C2'), ('A2','C2'), ('C','Opus'), ('A','Opus'), ('C2','Opus'),
             ('C','J'), ('F','K'), ('C','K'), ('J','Opus'), ('K','Opus')]
    return dict(arms=arms, comparisons={a+' to '+b:paired(passed[a],passed[b]) for a,b in pairs})


if __name__ == '__main__':
    print(json.dumps(report(json.loads(Path(sys.argv[1]).read_text())), indent=2))
