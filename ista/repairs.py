"""Summarize matched first passes and the separate retry replay on unseen projects."""
import argparse
import json

from ista.check import LAB
from quality.ista110.bundle import verified
from quality.ista110.lock import derived
from quality.ista110.report import MODELS, report, require
from quality.ista110.retry import replay
from quality.ista110.selection import LOCK, CONFIRM


def pooled(stats):
    solves = sum(s['solves'] for s in stats)
    elapsed = sum(s['request_s'] + s['grading_s'] + s.get('public_s',0) for s in stats)
    return dict(solves=solves, seconds=round(elapsed,3),
                retries=sum(len(s.get('retried',())) for s in stats),
                verified_per_hour=round(3600*solves/elapsed,2))


def comparison(*, all_first=False):
    require(derived()==(LOCK,CONFIRM),'Changed selection')
    groups = {mode:{m:[] for m in MODELS} for mode in ('direct','guided512')}
    stages = [(111,'confirm'),(112,'challenge')]
    if all_first:
        stages.append((114,'branch'))
    else:
        groups['direct_retry'] = {m:[] for m in MODELS}
    seen = set(c.id for c in verified('dev')[0])
    total = 0
    for number,stage in stages:
        cases,_=verified(stage)
        ids={c.id for c in cases}
        require(len(ids)==len(cases) and not (ids & seen),'Repeated task')
        total += len(ids)
        seen.update(ids)
        root=LAB.parent/f'lab-{number}/repairs'
        first=report(root,stage)
        require(first==json.loads((root/'summary.json').read_text()),'Check saved summary')
        if not all_first:
            second=replay(root,dict.fromkeys(MODELS,'direct'),'direct_visible.json',stage)
            require(second==json.loads((root/'direct_retry.json').read_text()),'Check saved direct_retry')
            for m in MODELS:
                groups['direct_retry'][m].append(second[m])
        for m in MODELS:
            for mode in ('direct','guided512'):
                measurements=first[m]['arms'][mode]
                require(not measurements['signal_errors'],'Unexpected reasoning mode')
                groups[mode][m].append(measurements)
    return dict(tasks=total, results={mode:{m:pooled(rows) for m,rows in models.items()}
                                     for mode,models in groups.items()})


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all-first', action='store_true',
                        help='Include Round 114 once and compare only matched first attempts')
    print(json.dumps(comparison(all_first=parser.parse_args().all_first),indent=2))
