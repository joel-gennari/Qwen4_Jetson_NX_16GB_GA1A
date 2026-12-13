"""Replay recorded results, or grade only manually reviewed private functions."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from time import monotonic

from quality.clarify31.report import guard
from quality.grade import grade
from quality.overlap34.problems import PROBLEMS, cases, tasks

OUT = Path('results/2026-12-13/lab-34')
ARMS = ('wait', 'accept', 'wait_change', 'interrupt', 'restart', 'salvage')


def collect(plan, trial):
    def read(folder, key):
        rows = [json.loads(line) for line in (folder/'rows.jsonl').read_text().splitlines()]
        answers = [json.loads(line) for line in (folder/key).read_text().splitlines()]
        for row, text in zip(rows, answers, strict=True):
            if hashlib.sha256(text.encode()).hexdigest() != row['answer_sha256']:
                raise ValueError('Changed reply')
        return rows, answers

    plans, _ = read(plan, 'plans.private')
    rows, answers = read(trial, 'answers.private')
    for r, answer in zip(rows, answers, strict=True):
        name, option = r['name'], r['option']
        checks = list(cases(name, option))
        start = monotonic()
        r['checks'] = dict(Counter(grade(name, answer, checks))) if r['finish'] == 'stop' else {'cutoff': len(checks)}
        r['grade_s'] = round(monotonic()-start, 5)
        if r['finish'] == 'stop' and r['checks'].get('pass') != len(checks):
            other = list(cases(name, 1-option))
            r['opposite_pass'] = all(x == 'pass' for x in grade(name, answer, other))
    return dict(health=[guard(d) for d in (plan, trial)], plans=plans, rows=rows)


def summary(data):
    names = [name for name, *_ in PROBLEMS]
    rows = data['rows']
    plans = data['plans']
    groups = {n: {r['arm']: r for r in rows if r['name'] == n} for n in names}
    if len(rows) != len(names)*len(ARMS):
        raise ValueError('Incomplete sample')
    expected = [(name, mode) for i, (name, _) in enumerate(tasks())
                for mode in ('clarification', 'early')[::1 if i % 2 == 0 else -1]]
    if expected != [(r['name'], r['planner']) for r in plans]:
        raise ValueError('Planner order')
    for name, g in groups.items():
        if set(g) != set(ARMS):
            raise ValueError('Missing trial')
        if len({g[a]['calls'][-1] for a in ('wait', 'accept')}) != 1 or len(
                {g[a]['calls'][-1] for a in ('wait_change', 'interrupt', 'restart')}) != 1:
            raise ValueError('Mismatched prompts')
        if g['restart']['reference_sha256'] != g['salvage']['reference_sha256']:
            raise ValueError('Changed reference')
        for arm, row in g.items():
            option = int(arm in ('wait', 'accept'))
            if row['option'] != option or sum(row['checks'].values()) != len(list(cases(name, option))):
                raise ValueError('Invalid policy or incomplete grade')
    result = {}
    for mode in ('clarification', 'early'):
        subset = [r for r in plans if r['planner'] == mode]
        conflicts = [r for r in subset if r['name'] in names]
        result[mode] = dict(detected=sum(bool(r.get('asked')) for r in conflicts),
                            unnecessary=sum(bool(r.get('asked')) for r in subset if r['name'] not in names),
                            invalid=sum(bool(r.get('invalid')) for r in subset),
                            conflict_s=round(sum(r['wall_s'] for r in conflicts), 5),
                            total_s=round(sum(r['wall_s'] for r in subset), 5))
    for arm in ARMS:
        group = [g[arm] for g in groups.values()]
        result[arm] = dict(solved=sum(set(r['checks']) == {'pass'} for r in group),
                           **{k: round(sum(r[k] for r in group), 4)
                              for k in ('first_s', 'wait_s', 'decision_s', 'grade_s')})
    for mode, arms in [('clarification', ('wait', 'wait_change')), ('early', ('accept', 'interrupt'))]:
        result[mode]['mixed_s'] = round(2 * result[mode]['conflict_s'] + sum(
            result[a]['decision_s'] + result[a]['wait_s'] for a in arms), 3)
    result['worst_change_delta_s'] = round(max(g['interrupt']['wait_s'] - g['wait_change']['wait_s']
                                                for g in groups.values()), 4)
    result['max_cancel_s'] = max(r['cancel_s'] for r in rows)
    return result


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--reviewed':
        data = collect(Path(sys.argv[2]), Path(sys.argv[3]))
        summary(data)
        print(json.dumps(data, indent=2))
    elif len(sys.argv) == 1:
        print(json.dumps(summary(json.loads((OUT/'run.json').read_text())), indent=2))
    else:
        raise SystemExit('Use no arguments or --reviewed plan_folder trial_folder')
