"""Aggregate sanitized measurements. Only --reviewed runs restricted grading."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

from chat import answer_check, clarification
from quality.clarify31.report import guard
from quality.public32.cases import assess, cases
from quality.public32.prepare import NAMES

OUT = Path('results/2026-12-13/lab-32')
REVIEW = tuple(NAMES)[::2]
TASKS = '638fe57b534cd17e843fac9875942942d6808111ef083c6935d5bab2524863fc'


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def collect(work):
    health = guard(work)
    tasks = (work/'tasks.json').read_text()
    if digest(tasks) != TASKS:
        raise ValueError('Changed prompts')
    original = {t['id']: t['prompt'] for t in json.loads(tasks)}
    problems, answers = {}, {}
    rows = [json.loads(s) for s in (work/'rows.jsonl').read_text().splitlines()]
    replies = [json.loads(s) for s in (work/'answers.private').read_text().splitlines()]
    for row, reply in zip(rows, replies, strict=True):
        index, stage = row['id'], row['stage']
        prompt = original[index]
        if stage == 'check':
            prompt += '\n\n' + clarification.INSTRUCTION
            try:
                if row['finish'] != 'stop' or not row['thought']:
                    raise ValueError()
                decision = 'ask' if clarification.parse(reply)['ask'] else 'clear'
            except ValueError:
                decision = 'invalid'
            if row['decision'] != decision:
                raise ValueError('Check classification')
            info = 'Use the requirements exactly as given.' if decision == 'ask' else ''
            problems[index] = clarification.confirmed(original[index], info)
        elif stage == 'warm':
            prompt = problems[index]
            answers[index] = reply
            row['empty'] = not reply.strip()
        elif stage == 'review':
            prompt = answer_check.prompt(problems[index], answers[index])
        elif stage != 'raw':
            raise ValueError('Unknown stage')
        if digest(prompt) != row['prompt_sha256'] or digest(reply) != row['answer_sha256']:
            raise ValueError('Modified input or output')
    for row, reply in zip(rows, replies, strict=True):
        if row['stage'] != 'check':
            row.update(assess(row['id'], reply, row['finish']))
    data = dict(health=health, rows=rows)
    report(data)
    return data


def group(rows):
    grouped = {i: {} for i in NAMES}
    order = []
    for row in rows:
        i, stage = row['id'], row['stage']
        if i not in grouped or stage in grouped[i]:
            raise ValueError('Unexpected call')
        grouped[i][stage] = row
        if (row['wall_s'] <= 0 or row['predicted_ms'] <= 0 or row['cache_n'] < 0
                or (stage != 'warm' and row['cache_n']) or row['finish'] not in ('stop', 'length')):
            raise ValueError('Check telemetry')
    for pos, (i, stages) in enumerate(grouped.items()):
        if not {'raw', 'check'} <= stages.keys():
            raise ValueError('Missing baseline or check')
        plan = stages['check']['decision']
        if plan not in ('invalid', 'ask', 'clear'):
            raise ValueError('Invalid classification')
        if plan != 'invalid' and (stages['check']['finish'] != 'stop' or not stages['check']['thought']):
            raise ValueError('Unfinished task check')
        expected = ['check']
        if plan != 'invalid':
            if 'warm' not in stages:
                raise ValueError('Missing answer')
            expected.append('warm')
            a, b = stages['raw'], stages['warm']
            if (a['prompt_sha256'] == b['prompt_sha256']) != (plan == 'clear'):
                raise ValueError('Inconsistent clarification')
            if plan == 'clear' and a['prompt_n'] != b['cache_n'] + b['prompt_n']:
                raise ValueError('Mismatched prompt length')
            if i in REVIEW and not b['empty']:
                expected.append('review')
        expected.insert(len(expected) if pos % 2 else 0, 'raw')
        order.extend((i, stage) for stage in expected)
        n = sum(1 for _ in cases(i))
        for stage, row in stages.items():
            if stage == 'check':
                continue
            passed = row['checks'] == {'pass': n} and row['finish'] == 'stop'
            if sum(row['checks'].values()) != n or (row['status'] == 'pass') != passed:
                raise ValueError('Inconsistent grade')
    if order != [(r['id'], r['stage']) for r in rows]:
        raise ValueError('Incomplete or reordered run')
    return grouped


def workflow(tasks, ids, stages, *, review_ids=()):
    rows = [tasks[i][stage] for i in ids for stage in stages if stage in tasks[i]]
    rows.extend(tasks[i]['review'] for i in review_ids if 'review' in tasks[i])
    status = {i: tasks[i].get('review' if i in review_ids else stages[-1], {}).get('status', 'blocked')
              for i in ids}
    solved = [i for i in ids if status[i] == 'pass']
    wall = sum(r['wall_s'] for r in rows)
    grading = sum(r.get('grade_s', 0) for r in rows)
    waits = [sum(r['wall_s'] for r in rows if r['id'] == i) for i in ids]
    total = wall + grading
    generated = sum(r['predicted_n'] for r in rows)
    return dict(tasks=len(ids), calls=len(rows), solved=solved, status=dict(Counter(status.values())),
                cutoffs=sum(r['finish'] == 'length' for r in rows),
                thought=sum(r['thought'] for r in rows), wall_s=round(wall, 3),
                median_wall_s=round(median(waits), 3), max_wall_s=round(max(waits), 3),
                grading_s=round(grading, 3), total_s=round(total, 3),
                solves_per_hour=round(len(solved)*3600/total, 2), generated=generated,
                generation_tps=round(generated*1000/sum(r['predicted_ms'] for r in rows), 2))


def paired(before, after):
    a, b = set(before['solved']), set(after['solved'])
    return dict(gains=sorted(b-a), losses=sorted(a-b), ties=before['tasks']-len(a ^ b))


def report(data):
    tasks = group(data['rows'])
    raw = workflow(tasks, NAMES, ['raw'])
    warm = workflow(tasks, NAMES, ['check', 'warm'])
    subset = workflow(tasks, REVIEW, ['check', 'warm'])
    reviewed = workflow(tasks, REVIEW, ['check', 'warm', 'review'])
    mixed = workflow(tasks, NAMES, ['check', 'warm'], review_ids=REVIEW)
    checks = {i: t['check'] for i, t in tasks.items()}
    pairs = [(t['raw'], t['warm']) for t in tasks.values() if t['check']['decision'] == 'clear']
    cache = dict(matched=len(pairs), reused=sum(w['cache_n'] for r, w in pairs),
                 prompt_tokens=sum(r['prompt_n'] for r, w in pairs),
                 identical=sum(r['answer_sha256'] == w['answer_sha256'] for r, w in pairs),
                 cold_read_s=round(sum(r['prompt_ms'] for r, w in pairs)/1000, 3),
                 warm_read_s=round(sum(w['prompt_ms'] for r, w in pairs)/1000, 3))
    changes = [i for i in REVIEW if 'review' in tasks[i] and
               tasks[i]['review']['answer_sha256'] != tasks[i]['warm']['answer_sha256']]
    return dict(health=data['health'], requests=len(data['rows']),
                route_counts=dict(Counter(r['route'] for r in data['rows'])),
                valid_questions=[i for i, r in checks.items() if r['decision'] == 'ask'],
                blocked=[i for i, r in checks.items() if r['decision'] == 'invalid'],
                check_s=round(sum(r['wall_s'] for r in checks.values()), 3),
                raw=raw, checked=warm, comparison=paired(raw, warm), matched_cache=cache,
                before_review=subset, after_review=reviewed, review_comparison=paired(subset, reviewed),
                checked_with_six_reviews=mixed,
                review_bytes_changed=changes)


if __name__ == '__main__':
    if len(sys.argv) == 1:
        result = report(json.loads((OUT/'run.json').read_text()))
    elif len(sys.argv) == 3 and sys.argv[1] == '--reviewed':
        result = collect(Path(sys.argv[2]))
    else:
        raise SystemExit('Usage: python3 -B -m quality.public32.report [--reviewed PRIVATE_RUN]')
    print(json.dumps(result, indent=2))
