"""Recompute per-workflow outcomes from measured requests and reviewed synthetic grades."""
from collections import Counter
from itertools import groupby
import json
from pathlib import Path
import re
from statistics import median

from ga1a_os.ista_session import REPAIR_SHA
from jetson.ista133.report import records
from jetson.ista135.report import R6
from jetson.ista138 import bundle
from quality import ista137
from quality.ista110.report import require
from quality.ista137 import challenge, expanded

ROOT = Path(__file__).resolve().parents[2]/'results/2026-12-19/lab-138'


def measured(folder, label):
    model = 'ista' if label == bundle.RETRY else (bundle.STAGES | bundle.EXTENSION)[label][0]
    original = model == 'qwen4'
    pin, start, *calls, end = records(folder, label)
    require(pin == {'router': R6 if original else REPAIR_SHA}, 'Router pin')
    require(start['label'] == end['label'] == label and start['batch'] == (1024 if original else 512)
            and end['routes'] == end['coding'] == len(calls)+1 and end['samples'] >= start['samples'] > 0
            and end['min_mib'] >= 1300 and end['max_c'] < 75, 'Dispatch or guard')
    if original:
        require(end['cuda_mib'] == [9576.77, 400.71], 'Wrong IQ1_M placement')
    else:
        require(start['checkpoints'] == 2 and end['restores'] == 0 and end['four_rows']
                and end['graph_hits'] > 0 and end['cuda_mib'] == [10359.55, 400.71], 'ISTA placement')
    if label == bundle.RETRY:
        jobs = json.loads((folder/'retry-inputs.json').read_text())
        require(jobs and all(j['model'] == 'ista' and j['budget'] == 4096 and j['limit'] == 5120
                             and j['target'] == 'both' and j['penalty'] == 0.0 and not j['partial']
                             for j in jobs), 'Retry settings')
    else:
        jobs = list(bundle.requests(label))
        for job in jobs:
            job.pop('prompt')
    for i, (row, job) in enumerate(zip(calls, jobs, strict=True)):
        for field in ('prompt_sha256','sha256','prior_sha256','feedback_sha256'):
            if field in row:
                require(re.fullmatch('[0-9a-f]{64}', row[field]), 'Invalid hash')
        require(row['index'] == i and all(row[k] == v for k, v in job.items()), 'Changed request')
        require(0 < row['tokens'] <= 32768-row['limit'] and row['cached'] == 0
                and 0 < row['generated'] <= row['limit'] and row['reasoning_events'] > 0
                and 0 < row['reasoning_boundary'] <= row['generated']
                and row['finish'] in ('stop', 'length') and 'sha256' in row
                and 0 < row['prompt_ms'] < row['seconds']*1000
                and 0 < row['gen_ms'] < row['seconds']*1000 and 0 <= row['accepted'] <= row['proposed'],
                'Invalid timing or answer')
    return calls, {k:end[k] for k in ('min_mib','max_c','samples')}


def validate_grade(grade, calls, totals, visible_count):
    require(grade['answers'] == [r['sha256'] for r in calls] and
            all(grade[k] == calls[0][k] for k in ('name', 'model', 'budget'))
            and grade['verify_ms'] >= 0 and grade['grade_ms'] >= 0, 'Wrong project or answers')
    statuses = grade['edits']
    allowed = ('applied', 'format', 'wrong_file', 'syntax', 'cutoff', 'read', 'search')
    for status, call in zip(statuses, calls, strict=True):
        require(status in allowed and (status == 'cutoff') == (call['finish'] == 'length'),
                'Inconsistent delivery')
    failure = next((s for s in statuses if s != 'applied'), 'applied')
    require(grade['delivery'] == ('cutoff' if 'cutoff' in statuses else failure), 'Partial pair')
    result, visible = grade['result'], grade['visible']
    if failure != 'applied':
        require(visible is None and result is None, 'Partial answer graded')
        return False
    require(visible and visible['total'] == visible_count and 0 <= visible['passed'] <= visible_count
            and result and grade['grade_ms'] > 0, 'Missing checks')
    for part, total in totals.items():
        item = result[part]
        require(item['total'] == total and 0 <= item['passed'] <= total
                and (item['status'] == 'pass') == (item['passed'] == total), 'Wrong independent checks')
    passed = all(result[k]['status'] == 'pass' for k in totals)
    require(result['solved'] is passed, 'Incorrect outcome')
    return passed and visible['passed'] == visible_count


def summarize(rows, grades, solved, *, attempts=None):
    seconds = sum(r['seconds'] for r in rows)
    verification = sum(g['verify_ms'] + g['grade_ms'] for g in (attempts or grades)) / 1000
    thinking = [r['reasoning_boundary'] for r in rows]
    parts = ('first','second','caller')
    final = [g for g in grades if g['result']]
    return dict(solved=solved, projects=len(grades), requests=len(rows),
                hidden_checks_passed=sum(g['result'][k]['passed'] for g in final for k in parts),
                visible_checks_passed=sum(g['visible']['passed'] for g in final),
                unsupported=[g['name'] for g in grades if g['result'] and any(
                    g['result'][part]['status'] == 'unsupported' for part in ('first', 'second', 'caller'))],
                delivery=dict(Counter(g['delivery'] for g in grades)),
                passed_by_part={part:sum(bool(g['result']) and g['result'][part]['status'] == 'pass'
                                         for g in grades) for part in ('first', 'second', 'caller')},
                request_s=round(seconds, 3), verification_s=round(verification, 3),
                seconds_per_project=round(seconds/len(grades), 2),
                fixes_per_hour=round(len(solved)*3600/(seconds+verification), 2),
                generation_tps=round(sum(r['generated'] for r in rows)*1000/sum(r['gen_ms'] for r in rows), 2),
                median_reasoning_boundary=median(thinking),
                near_limit=sum(r['reasoning_boundary'] >= r['budget']-4 for r in rows))


def batches(folder, labels):
    rows, grades, guards = [], [], {}
    for label in labels:
        calls, guards[label] = measured(folder, label)
        rows.extend(calls)
        grades.extend(json.loads((folder/(label+'-grades.json')).read_text()))
    require(len({g['name'] for g in grades}) == len(grades), 'Duplicate project')
    totals = ista137.counts() | ista137.counts(True) | challenge.counts()
    hard = set(challenge.counts())
    visible = expanded.manifest()
    for (name, group), grade in zip(groupby(rows, key=lambda r: r['name']), grades, strict=True):
        count = 207 if name in hard else visible[name]['total']
        validate_grade(grade, list(group), totals[name], count)
    return rows, grades, guards


def outcomes(rows, grades, attempts=None):
    metrics = {}
    hard = set(challenge.counts())
    for key in ('combined', 'hard'):
        subset = [g for g in grades if key == 'combined' or g['name'] in hard]
        if not subset:
            continue
        names = {g['name'] for g in subset}
        solved = [g['name'] for g in subset if not bundle.needs_retry(g) and g['result']['solved']]
        metrics[key] = summarize([r for r in rows if r['name'] in names], subset, solved,
                                 attempts=[g for g in (attempts or grades) if g['name'] in names])
    return metrics


def stage(folder, label):
    rows, grades, guards = batches(folder, [label])
    return dict(guard=guards[label], **outcomes(rows, grades))


def supervised(folder, labels, reuse=False):
    first, initial, _ = batches(folder, labels)
    changed, retries, _ = batches(folder, [bundle.RETRY])
    eligible = [g for g in initial if bundle.needs_retry(g)]
    require(all(bool(g['issue_sha256']) == bundle.needs_retry(g) for g in initial), 'Retry eligibility')
    if reuse:
        # Only reuse the same failure, identical original input and answer, and same feedback.
        source, old_grades, _ = batches(folder, ['ista2048'])
        parents = {r['name']:r for r in source}
        old = {g['name']:g for g in old_grades}
        for row in first:
            require(parents[row['name']]['prompt_sha256'] == row['prompt_sha256'], 'Inputs changed')
        if any(g['name'] not in {r['name'] for r in changed}
               or any(g[k] != old[g['name']][k] for k in ('delivery','answers','issue_sha256','visible'))
               for g in eligible):
            return None
        names = {g['name'] for g in eligible}
        changed = [r for r in changed if r['name'] in names]
        retries = [g for g in retries if g['name'] in names]
    for g, row in zip(eligible, changed, strict=True):
        require(row['name'] == g['name'] and row['prior_sha256'] == g['answers'][0]
                and row['feedback_sha256'] == g['issue_sha256'] and g['issue_sha256']
                and row['regenerate'] is (g['delivery'] != 'applied'), 'Failed evidence binding')
    final = {g['name']:g for g in retries}
    grades = [final.get(g['name'], g) for g in initial]
    return dict(reused=list(final) if reuse else [], **outcomes(first+changed, grades, initial+retries))


def report(folder=ROOT):
    for is_hard in (True, False):
        require(expanded.freeze(is_hard) == expanded.manifest(is_hard), 'Visible checks changed')
    result = {}
    for label, (model, budget) in bundle.STAGES.items():
        labels = [label, label+'more'] if budget == 4096 else [label]
        rows, grades, guards = batches(folder, labels)
        require(len(grades) == (3 if budget == 1024 else 9), 'Incomplete budget arm')
        entry = result[label] = dict(guards=guards, **outcomes(rows, grades))
        for group in ('hard', 'combined'):
            if group == 'combined' and budget == 1024:
                continue
            base = result[model+'512'][group]['solved']
            current = entry[group]['solved']
            entry[group]['lost'] = [name for name in base if name not in current]
            entry[group]['gained'] = [name for name in current if name not in base]
    result['retry_only'] = stage(folder, bundle.RETRY)
    result['supervised2048'] = supervised(folder, ['ista2048'])
    result['supervised4096'] = supervised(folder, ['ista4096', 'ista4096more'], reuse=True)
    return result


if __name__ == '__main__':
    print(json.dumps(report(), indent=2))
