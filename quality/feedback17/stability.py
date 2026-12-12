"""Decode rotated label selections and compare them with direct answers."""
import csv
import json
from pathlib import Path
import sys

from quality.feedback17.report import HERE, TASKS, report


def stability(out):
    if (out/'exit').read_text().strip() != '0':
        raise ValueError('Failed run')
    fragments = (out/'frozen.sha256').read_bytes() == (HERE/'fragments.sha256').read_bytes()
    if not fragments and (out/'frozen.sha256').read_bytes() != (HERE/'rotate.sha256').read_bytes():
        raise ValueError('Unknown run')
    original = out.parent/'direct'
    control = report(original)['direct']
    key = json.loads((HERE.parent/'repairs/key.json').read_text())
    options = json.loads((HERE/'allowed.json').read_text())
    probe, *rows = map(json.loads, (out/'rows.jsonl').read_text().splitlines())
    first, *baseline = map(json.loads, (original/'rows.jsonl').read_text().splitlines())
    count = 3 if fragments else 2
    if first != probe or len(rows) != count*len(TASKS):
        raise ValueError('Unexpected probe or request count')
    with (out/'guard.csv').open() as f:
        guard = list(csv.DictReader(f))
    peak = max(float(r['max_C']) for r in guard)
    ram = min(int(r['available_MiB']) for r in guard)
    if peak >= 75 or ram < 1200:
        raise ValueError('Guard triggered')
    results = {0: {r['task']: r['steps'][0]['patch'] for r in baseline}, 1: {}, 2: {}}
    if fragments:
        results[0].clear()
    invalid = cutoffs = 0
    for i, r in enumerate(rows):
        name, shift, step = r['task'], r['shift'], r['step']
        index = i // count
        order = (index + i%3) % 3 if fragments else (1, 2, 2, 1)[i % 4]
        if name != list(TASKS)[index] or shift != order:
            raise ValueError('Order mismatch')
        code = step['patch']
        if not fragments:
            code = code.translate(str.maketrans('ABC', 'BCA' if shift == 1 else 'CAB'))
        if (step['finish'] not in ('stop', 'length') or step.get('observed')
                or step['cached'] or not 0 < step['wall_s'] <= 90
                or step['route'] != baseline[index]['steps'][0]['route']):
            raise ValueError('Invalid step')
        if step['finish'] == 'length':
            cutoffs += 1
            code = None
        elif code is None:
            invalid += 1
        elif code not in options[name]:
            raise ValueError('Filter violation')
        results[shift][name] = code
    solved = {s: [k for k, v in answers.items() if v and not key[k][v]] for s, answers in results.items()}
    stable = [name for name in TASKS if all(name in a for a in solved.values())]
    status = (dict(advance=min(map(len, solved.values())) >= 6 and len(stable) >= 4
                   and not invalid and not cutoffs) if fragments else
              dict(retained=set(stable) == set(control['solved'])))
    return dict(peak_C=peak, min_available_MiB=ram, solved=solved, stable=stable,
                **status, invalid=invalid, cutoffs=cutoffs,
                wall_s={s: round(sum(r['step']['wall_s'] for r in rows if r['shift']==s), 3)
                        for s in sorted({r['shift'] for r in rows})})


if __name__ == '__main__':
    print(json.dumps(stability(Path(sys.argv[1])), indent=2))
