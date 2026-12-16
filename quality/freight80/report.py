"""Publish bounded counters and file hashes. Keep the private queue and logs local."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

from .task import STEPS


def dispatches(rows, usage):
    # Invalid replies consume a reservation but the provider returns no timing.
    recorded={call['attempt']:call['step'] for call in usage}
    if len(recorded)!=len(usage):
        raise ValueError('Duplicate usage')
    for index,row in enumerate(rows,1):
        if row['attempts']!=index:
            raise ValueError('Mismatched dispatch')
        step=recorded.pop(index,None)
        if step is None:
            if len(row['failed'])!=1 or list(row['failed'].values())!=[['invalid_reply']]:
                raise ValueError('Missing call')
            step=next(iter(row['failed']))
        yield step,row
    if recorded:
        raise ValueError('Extra call')


def blocked(progress):
    rows=[json.loads(line) for line in progress.read_text().splitlines()]
    final=rows.pop()
    state=rows[-1]
    if final['status']!='blocked' or state['reason']!='no_ready_step':
        raise ValueError('Expected blocked study')
    if not state['stops'] or len(list(dispatches(rows[:-1], final['usage'])))!=state['attempts']:
        raise ValueError('Check blocked attempts')
    failures=[row['failed'] for row in rows if row['failed'] and row['status']=='queued']
    observed=[e for row in rows for e in row['events'] if e['failures']]
    return dict(status=final['status'],seconds=final['seconds'],attempts=state['attempts'],
                accepted=state['done'],stops=state['stops'],
                failures=failures, verifier_rejections=observed)


def report(progress, telemetry, game):
    rows=[json.loads(line) for line in progress.read_text().splitlines()]
    final=rows.pop()
    if final['status']!='complete' or rows[-1]['status']!='complete':
        raise ValueError('Run did not finish')
    keys=[step[0] for step in STEPS]
    if rows[-1]['done']!=keys or [e['contract'] for e in rows[-1]['events'][-len(keys):]]!=keys:
        raise ValueError('Missing final verification')
    if any(e['failures'] for e in rows[-1]['events'][-len(keys):]):
        raise ValueError('Final verification failed')
    stages={k:[] for k in keys}
    for key,row in dispatches(rows,final['usage']):
        if key in row['done']:
            stages[key].append('pass')
        else:
            codes=row['failed'][key]
            prefix='functional' if row['events'] else 'delivery'
            stages[key].append(prefix+'/'+'+'.join(codes))
    if not all(v[-1]=='pass' for v in stages.values()):
        raise ValueError('Missing successful candidate')
    with telemetry.open() as stream:
        samples=list(csv.DictReader(stream))
    peak=max(float(row['max_C']) for row in samples)
    ram=min(int(row['available_MiB']) for row in samples)
    if peak>=75 or ram<1200:
        raise ValueError('Guard limits')
    hashes={name:sha256((game/name).read_bytes()).hexdigest() for _,name,*_ in STEPS}
    if final['sha256']!=hashes:
        raise ValueError('Game differs from accepted output')
    tokens=sum(call['tokens'] for call in final['usage'])
    secs=sum(call['generation_ms'] for call in final['usage'])/1000
    return dict(steps=stages,first_pass=sum(len(v)==1 for v in stages.values()),
                recovered=sum(len(v)>1 for v in stages.values()),
                calls=len(rows),timed_calls=len(final['usage']),timed_tokens=tokens,timed_seconds=round(secs,3),
                timed_generation_rate=round(tokens/secs,2),elapsed_seconds=final['seconds'],
                peak_C=peak,minimum_MiB=ram,sha256=hashes)


if __name__=='__main__':
    print(json.dumps(report(*map(Path,sys.argv[1:])),indent=2))
