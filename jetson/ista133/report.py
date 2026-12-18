"""Recompute Round 133 from public timing records, digests and reviewed counts."""
from hashlib import sha256
import json
from pathlib import Path

from ga1a_os.ista_session import LONG_SHA
from jetson.ista133 import grade, traces
from quality.ista110.report import require, validate
from quality.ista131.report import originals

ROOT = Path(__file__).resolve().parents[2]/'results/2026-12-18/lab-133'
KINDS = ('fresh', 'edit', 'follow')


def records(root, name):
    rows = list(map(json.loads, (root/(name+'.jsonl')).read_text().splitlines()))
    require(rows.pop() == dict(restored=True), 'Restoration missing')
    return rows


def load(rows, label, batch, count):
    start, *calls, end = rows[:count+2]
    del rows[:count+2]
    require(start['label'] == end['label'] == label and len(calls) == count, 'Missing load')
    require(start['batch'] == batch and start['checkpoints'] == (0 if batch == 128 else 2),
            'Wrong profile')
    require(end['routes'] == end['coding'] == count+1 and end['four_rows']
            and end['graph_hits'] > 0 and end['min_mib'] >= 1300 and end['max_c'] < 75,
            'Guard or dispatch failure')
    for row in calls:
        require(0 <= row['cached'] < row['tokens'] <= 31744 and 0 < row['generated'] <= 1024
                and 0 < row['prompt_ms'] < 1000*row['seconds'], 'Invalid timing')
        if batch == 128 or row.get('kind', 'fresh') == 'fresh':
            require(row['cached'] == 0, 'Unexpected reuse')
    return calls


def recall(rows, kinds):
    for row, kind in zip(rows, kinds, strict=True):
        value = {'fresh':'RED JADE BLUE', 'replace':'PINK JADE GOLD'}.get(kind, 'RED JADE GOLD')
        require(row['kind'] == kind and row['match'] and row['finish'] == 'stop'
                and row['sha256'] == sha256(value.encode()).hexdigest(), 'Changed codes')
        if kind == 'replace':
            require(row['cached'] < 100, 'Reused changed opening')


def paired(rows):
    expected = traces.expected()
    arms = {'A':{}, 'B':{}}
    for i, arm in enumerate('ABBAAB'):
        index = i//2
        name = traces.cases()[index]['name']
        calls = load(rows, arm+str(index), 128 if arm == 'A' else 512, 3)
        for row, kind in zip(calls, KINDS, strict=True):
            key = name, kind
            require((row['case'], row['kind']) == key and row['finish'] == 'stop'
                    and row['sha256'] == expected[key], 'Incorrect trace')
            if arm == 'B' and kind != 'fresh':
                require(row['cached'] > 0, 'Missed trace prefix')
            arms[arm][key] = row
    require(all(arms['A'][k]['tokens'] == arms['B'][k]['tokens'] for k in expected),
            'Different trace inputs')
    result = {}
    for kind in KINDS:
        stats = {}
        for arm, data in arms.items():
            group = [row for (_, turn), row in data.items() if turn == kind]
            seconds = sum(r['seconds'] for r in group)
            prompt = sum(r['prompt_ms'] for r in group)/1000
            tokens = sum(r['tokens'] for r in group)
            cached = sum(r['cached'] for r in group)
            stats[arm] = dict(correct=len(group), seconds=round(seconds,3), prompt_s=round(prompt,3),
                              tokens=tokens, cached=cached, processed_per_s=round((tokens-cached)/prompt,2))
        metric = 'prompt_s' if kind == 'fresh' else 'seconds'
        require(stats['B'][metric] < stats['A'][metric], 'No improvement')
        result[kind] = stats
    return result


def repairs(rows, grades):
    bank = grade.cases()
    solved = []
    for (job, _), row, score in zip(originals(), rows, grades, strict=True):
        require(row['name'] == job['name'] and row['tokens'] == job['input'] <= 2048
                and row['cached'] == 0
                and row['finish'] in ('stop','length'), 'Unmatched repair')
        check(row, score, bank[row['name']])
        if score['solved']:
            solved.append(row['name'])
    return dict(passed=solved, solves=len(solved), seconds=round(sum(r['seconds'] for r in rows),3),
                cutoffs=sum(r['finish']=='length' for r in rows))


def check(row, score, case):
    def receipt(data):
        return dict(data, arm='guided512', answer_sha256=data['sha256'])
    validate(receipt(row), receipt(score), case)


def workstation(root):
    rows = records(root,'workstation')
    for r in rows:
        require(r['min_mib'] >= 1300 and r['max_c'] < 75 and r['seconds'] > 0, 'Client guard')
    for r, name in zip(rows[:5], ('chat','follow','reset','project','edit'), strict=True):
        require(r['probe'] == name and r['match'], 'Client recall failure')
    labels = ('0A0','0A1','0B0','0B1','1B0','1B1','1A0','1A1')
    for row, label in zip(rows[5:], labels, strict=True):
        require(row['frame'] == label, 'Missing project turn')
    edits = {r['frame']:r for r in rows[5:]}
    pairs = [[edits[f'{i}{arm}1']['seconds'] for arm in 'AB'] for i in range(2)]
    return dict(probes={r['probe']:r['seconds'] for r in rows[:5]},
                old_exact=sum(r['exact'] for k,r in edits.items() if k[1]=='A'),
                new_exact=sum(r['exact'] for k,r in edits.items() if k[1]=='B'),
                follow_s=pairs, accept=all(a>b for a,b in pairs)
                and all(r['exact'] for r in edits.values() if r['frame'][1]=='B'))


def report(root=ROOT):
    screen = records(root, 'screen')
    require(screen.pop(0) == dict(router=LONG_SHA), 'Unverified build')
    for batch in (256,512):
        recall(load(screen, 'batch'+str(batch), batch, 4), (*KINDS,'replace'))
    a = records(root, 'control')
    b = records(root, 'confirm')
    timings = paired(b)
    before = load(a, 'control', 128, 20)
    after = load(b, 'quality', 512, 24)
    require(not (screen or a or b), 'Unexpected records')
    project, *full = after[20:]
    grades = json.loads((root/'grades.json').read_text())
    baseline = repairs(before, grades['control'])
    candidate = repairs(after[:20], grades['quality'])
    require(set(baseline['passed']) <= set(candidate['passed']), 'Lost a repair')
    pairs = list(zip(before, after[:20], strict=True))
    require(all(x['tokens'] == y['tokens'] for x,y in pairs), 'Different repair inputs')
    same = sum(x['sha256'] == y['sha256'] for x,y in pairs)
    require(project['project'] and project['tokens'] == 10795 and project['finish'] == 'stop'
            and grades['project']['solved'], 'Long repair failure')
    check(dict(project, name='page_chunks'), grades['project'], grade.cases()['page_chunks'])
    recall(full, ('fresh','edit','repeat'))
    require(all(r['tokens'] == 31721 for r in full) and min(r['cached'] for r in full[1:]) >= 31000,
            'Near-limit reuse failure')
    return dict(workstation=workstation(root), traces=timings, control=baseline, candidate=candidate, identical_repairs=same,
                long_repair_seconds=project['seconds'],
                near_limit={r['kind']:dict(seconds=r['seconds'], cached=r['cached'],
                                          prompt_ms=r['prompt_ms']) for r in full})


if __name__ == '__main__':
    print(json.dumps(report(), indent=2))
