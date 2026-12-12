"""Replay all acceptance decisions using public checks alone. No generated code runs here."""
import argparse
from collections import Counter
import json
from statistics import median

from quality.round19 import prepare as p
from quality.round19.evaluate import verify


def accepted(record):
    return all(map(p.public, record['results']))


def solved(record):
    return all(part['status'] == 'pass' for part in record['results'])


def validate(task, row, multi):
    targets = [task] if not multi else task[2:5]
    if multi and row.get('arm') == 'rewrite':
        targets = [targets[row['part']]]
    if len(row['results']) != len(targets):
        raise ValueError('Missing component')
    for fn, part in zip(targets, row['results']):
        checks = part['checks']
        if len(checks) != (0 if part['status'] in ('cutoff','format','incomplete') else len(fn[-2])+len(fn[-1])):
            raise ValueError('Missing cases')
        if (part['status'] == 'pass') != (set(checks) == {'pass'}):
            raise ValueError('Invalid verdict')


def summarize(policy):
    wins, false_passes, flagged, costs, calls = [], [], [], [], []
    for name, (final, attempts) in policy.items():
        if solved(final):
            wins.append(name)
        elif accepted(final):
            false_passes.append(name)
        else:
            flagged.append(name)
        costs.append(sum(r.get('wall_s', 0)+r['grade_s'] for r in attempts))
        calls.extend(attempts)
    req = [r for r in calls if 'arm' in r]
    return dict(solves=len(wins), requests=len(req), cutoffs=sum(r['finish']=='length' for r in req),
                tokens=sum(r['tokens'] for r in req), false_passes=false_passes, flagged=flagged,
                component_status=dict(Counter(v['status'] for r in req for v in r['results'])),
                request_s=round(sum(r['wall_s'] for r in req), 4),
                grading_s=round(sum(r['grade_s'] for r in calls), 5),
                total_s=round(sum(costs), 4), median_s=round(median(costs), 4),
                solves_hour=round(3600*len(wins)/sum(costs), 2))


def report(label):
    folder = p.ROOT/label
    multi = label.startswith('projects')
    first, retries = (p.read(folder/(stage+'.jsonl')) for stage in ('first','next'))
    verify(p.jobs(label,'first'), first)
    verify(p.jobs(label,'next'), retries)
    joined = p.read(folder/'combined.jsonl') if multi else []
    tasks = {t[0]: t for t in p.bank(label)}
    for r in first + retries + joined:
        validate(tasks[r['name']], r, multi)
    if multi and [r['name'] for r in joined] != [r['name'] for r in first if not accepted(r)]:
        raise ValueError('Wrong reassembly')
    initial, control, improved = {}, {}, {}
    for name in tasks:
        original, *other = [r for r in first if r['name']==name]
        if original['arm']=='examples':
            original, other = other[0], [original]
        initial[name] = (original, [original])
        control[name] = improved[name] = initial[name]
        if accepted(original):
            continue
        attempts = [r for r in retries if r['name']==name]
        if multi:
            repeat, = [r for r in attempts if r['arm']=='repeat']
            final, = [r for r in joined if r['name']==name]
            control[name] = (repeat, [original, repeat])
            improved[name] = (final, [original]+[r for r in attempts if r['arm']=='rewrite']+[final])
        else:
            second, = other
            control[name] = (second, [original, second])
            if accepted(second):
                improved[name] = control[name]
            else:
                final, = attempts
                improved[name] = (final, [original, second, final])
    base = initial if multi else control
    a, b, c = map(summarize, [initial,control,improved])
    gains = [n for n in tasks if solved(improved[n][0]) and not solved(base[n][0])]
    losses = [n for n in tasks if solved(base[n][0]) and not solved(improved[n][0])]
    behavioral = [n for n in gains if any('wrong' in v['checks'] and set(v['checks']) <= {'pass','wrong'}
                                         for r in base[n][1] for v in r['results'])]
    ref = a if multi else b
    eligible = (len(gains)>=2 and not losses and c['cutoffs']<=ref['cutoffs']
                and c['total_s'] <= (3 if multi else 2)*ref['total_s']
                and (c['solves']>b['solves'] if multi else bool(behavioral)))
    return dict(first=a, control=b, targeted=c, gains=gains, losses=losses,
                behavioral_candidates=behavioral, numeric_gate=eligible)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('label', choices=p.BANKS)
    print(json.dumps(report(parser.parse_args().label), indent=2))
