"""Grade reviewed candidates privately, then replay totals from anonymised measurements."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import monotonic

from chat import clarification
from quality.clarify31.report import guard
from quality.grade import grade
from .prepare import digest, inputs
from .workflow import generate, planning
from .tasks import TASKS


def assess(task, answer, finish, tests):
    start = monotonic()
    if finish != 'stop':
        status = 'cutoff' if finish == 'length' else 'blocked'
        checks = Counter({status:len(tests)})
    else:
        checks = Counter(grade(task['name'], answer, tests))
        if checks['pass'] == len(tests):
            status = 'pass'
        elif checks.keys() & {'signature', 'parse'}:
            status = 'format'
        elif checks.keys() & {'unsupported','timeout','resource-limit'}:
            status = 'restricted'
        else:
            status = 'behavior'
    return dict(status=status, checks=dict(checks), grade_s=round(monotonic()-start,6))


def read_private(work):
    rows = [json.loads(s) for s in (work/'rows.jsonl').read_text().splitlines()]
    replies = [json.loads(s) for s in (work/'answers.private').read_text().splitlines()]
    for row, reply in zip(rows, replies, strict=True):
        if (digest(reply) != row['answer_sha256'] or not row['thought']
                or row['finish'] not in ('stop','length') or row['wall_s'] <= 0
                or row['predicted_ms'] <= 0 or row['cache_n'] < 0
                or (row['cache_n'] and (row['arm'],row['stage']) != ('B','answer'))):
            raise ValueError('Invalid response or telemetry')
        yield row, reply


def collect(work, tasks, bank, follow=False):
    """Only call after reviewing every visible synthetic candidate as text."""
    health = guard(work)
    jobs = json.loads((work/'jobs.json').read_text())
    calls = iter(read_private(work))
    measurements = []
    problems = inputs(tasks)
    if not follow:
        codex = json.loads((work.parent/'solutions.private').read_text())
        if codex.keys() != problems.keys():
            raise ValueError('Incomplete comparison')
    for pos,(task,job) in enumerate(zip(tasks,jobs,strict=True)):
        key = task['id']
        if key != job['id']:
            raise ValueError('Task order')
        records = {}
        candidates = {}

        def replay(arm, stage, text, budget=512):
            row, answer = next(calls)
            expected = (key,arm,stage,digest(text),256 if stage == 'check' else budget)
            if tuple(row[k] for k in ('id','arm','stage','prompt_sha256','budget')) != expected:
                raise ValueError('Changed request')
            records.setdefault(arm, []).append(row)
            if stage == 'answer':
                candidates[arm] = answer, row['finish']
            if stage == 'check':
                try:
                    row['decision'] = 'ask' if clarification.parse(answer)['ask'] else 'clear'
                except ValueError:
                    row['decision'] = 'invalid'
                if row['finish'] != 'stop':
                    row['decision'] = 'invalid'
            if stage == 'plan':
                row['words'] = len(answer.split())
            return answer, row['finish']

        if follow:
            for req in job['requests']:
                replay(req[0], 'answer', req[1], req[2])
        else:
            problem = problems[key]
            if problem != job['problem']:
                raise ValueError('Changed problem')
            generate(pos, problem, job['external'], replay, clarification)
            for arm, text, reply in [('D',planning(problem),job['external']),('E',problem,codex[key])]:
                records.setdefault(arm, []).insert(0,dict(source='Codex',prompt_sha256=digest(text),
                    answer_sha256=digest(reply),words=len(reply.split())))
            candidates['E'] = codex[key], 'stop'
        tests = bank(key)
        for arm, trace in records.items():
            answer, finish = candidates.get(arm, ('','blocked'))
            score = assess(task, answer, finish, tests)
            measurements.append(dict(id=key,group=task['group'],arm=arm,calls=trace,**score))
    if next(calls, None) is not None:
        raise ValueError('Unexpected extra calls')
    return dict(guard=health, rows=measurements)


def summary(data):
    rows = data['rows']
    keys = {r['id'] for r in rows}
    result = {}
    for arm in sorted({r['arm'] for r in rows}):
        group = [r for r in rows if r['arm']==arm]
        if len(group)!=len(keys) or {r['id'] for r in group} != keys:
            raise ValueError('Unpaired measurements')
        solved = [r for r in group if r['status']=='pass']
        q = [call for r in group for call in r['calls'] if 'wall_s' in call]
        tokens = sum(c['predicted_n'] for c in q)
        elapsed = sum(c['wall_s'] for c in q)
        grading = sum(r['grade_s'] for r in group)
        result[arm] = dict(solved=len(solved), by_group=dict(Counter(r['group'] for r in solved)),
            failures={r['id']:r['status'] for r in group if r['status']!='pass'},
            checks_passed=sum(r['checks'].get('pass',0) for r in group),
            checks=sum(sum(r['checks'].values()) for r in group),
            qwen_requests=len(q), qwen_s=round(elapsed,3), grading_s=round(grading,3),
            qwen_tokens=tokens, cutoffs=sum(c['finish']=='length' for c in q),
            qwen_tps=round(tokens*1000/sum(c['predicted_ms'] for c in q),2) if q else None,
            fixes_per_hour=None if arm in ('D','E') else round(3600*len(solved)/(elapsed+grading),1))
    return result


if __name__ == '__main__':
    print(json.dumps(summary(json.loads(Path(sys.argv[1]).read_text())),indent=2))
