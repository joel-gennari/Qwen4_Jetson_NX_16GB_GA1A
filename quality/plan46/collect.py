"""Private collection only. Inspect ALL visible synthetic outputs before grading."""
import argparse
import json
from pathlib import Path
import re
from time import monotonic

from quality.clarify31.report import guard
from quality.decomp45.collect import verify
from quality.decomp45.prepare import build, digest
from quality.decomp45.report import assess, read_private
from quality.decomp45.solve import correction
from quality.grade import grade
from quality.public32.prepare import RULES
from .cases import cases, examples
from .extra import generate as extended
from .prepare import jobs
from .schedule import generate
from .tasks import TASKS


def checked(work, expected, schedule=generate):
    """Match every request including the actual plan fed back to the solver."""
    health = guard(work)
    verify(work, expected)
    calls = iter(read_private(work))
    records = {}
    for i, job in enumerate(expected):
        def replay(arm, stage, text, budget=512):
            row, reply = next(calls)
            key = job['id'], arm
            if (tuple(row[k] for k in ('id', 'arm', 'stage', 'prompt_sha256', 'budget', 'route'))
                    != (*key, stage, digest(text), budget, 'coding')):
                raise ValueError('Unexpected request or route')
            record = records.setdefault(key, dict(calls=[], finish='blocked', answer=''))
            record['calls'].append(row)
            if stage == 'answer':
                record.update(answer=reply, finish=row['finish'])
            return reply, row['finish']

        if 'requests' in job:
            for arm, text, budget in job['requests']:
                replay(arm, 'answer', text, budget)
        else:
            schedule(i, job['problem'], job['external'], replay, None)
    if next(calls, None) is not None:
        raise ValueError('Unexpected extra requests')
    return health, records


def screen(first):
    # This phase has no access to hidden grades or the other model's replies.
    screens = {}
    for task in TASKS:
        key = task['id']
        probes = examples(key)
        screens[key] = {}
        for arm in 'AC':
            item = first[key, arm]
            start = monotonic()
            eligible = (item['finish'] == 'stop' and bool(item['answer'].strip())
                        and digest(item['answer']) != UNSAFE_ROTOR)
            checks = grade(task['name'], item['answer'], probes) if eligible else ['blocked']*len(probes)
            screens[key][arm] = dict(checks=checks, grade_s=round(monotonic()-start, 6),
                                      answer_sha256=digest(item['answer']))
    return screens


def followups(first, screens):
    requests = []
    for i, task in enumerate(TASKS):
        key = task['id']
        probes = examples(key)
        batch = []
        for arm in ('AC', 'CA')[i % 2]:
            item = first[key, arm]
            data = screens[key][arm]
            if digest(item['answer']) != data['answer_sha256']:
                raise ValueError('Changed answer since screen')
            failed = [pair for pair, status in zip(probes, data['checks'], strict=True)
                      if status != 'pass']
            if failed and item['finish'] == 'stop' and item['answer'].strip():
                raw = dict(task=task['prompt'], implementation=item['answer'], examples=failed[:2])
                batch.append([arm+'2', RULES+correction(json.dumps(raw)), 1024])
        if batch:
            requests.append(dict(id=key, requests=batch))
    return requests


# Added after text review, before any hidden scores. Refuse the reviewed
# exponential implementation even if a different workflow reproduces it.
UNSAFE_ROTOR = '2f5eb2d5a004cd064dd0fa9fde41f4997f1054a85109a5de199401c6790e5efe'


def safe_assess(task, text, finish, tests):
    if digest(text) == UNSAFE_ROTOR:
        return dict(status='restricted', checks={'unsafe-memory':len(tests)}, grade_s=0)
    return assess(task, text, finish, tests)


def score(root, health, first, screens):
    requests = followups(first, screens)
    guard2, second = checked(root/'retry', requests) if requests else (None, {})
    health3, more = checked(root/'extra', jobs(), extended)
    first = first | more
    rows = []
    for task in TASKS:
        key = task['id']
        tests = cases(key)
        web = (root/(key+'.private')).read_text()
        for arm in ('A', 'C', 'F', 'G', 'J', 'K', 'Opus', 'A2', 'C2'):
            extra = 0
            if arm == 'Opus':
                item = dict(answer=web, finish='stop')
                trace = [dict(source='Opus 5 Medium project', answer_sha256=digest(web),
                              task_sha256=digest(RULES+task['prompt']))]
            else:
                original = first[key, arm[0]]
                item = second.get((key, arm), original)
                trace = original['calls']
                if arm.endswith('2'):
                    extra = screens[key][arm[0]]['grade_s']
                    if item is not original:
                        trace = trace + item['calls']
            if arm.endswith('2') and item is original:
                prior = next(r for r in rows if r['id']==key and r['arm']==arm[0])
                rows.append(dict(prior, arm=arm, grade_s=round(prior['grade_s'] + extra, 6)))
                continue
            result = safe_assess(task, item['answer'], item['finish'], tests)
            result['grade_s'] = round(result['grade_s'] + extra, 6)
            if result['status'] == 'format' and item['finish'] == 'stop':
                blocks = re.findall(r'^```(?:py|python)?[ \t]*\n(.*?)^```[ \t]*$',
                                    item['answer'], re.M | re.S)
                if len(blocks) == 1:
                    result['code_only'] = safe_assess(task, blocks[0], 'stop', tests)
            rows.append(dict(id=key, group=task['group'], arm=arm, calls=trace, **result))
    return dict(first=health, extra=health3, retry=guard2, screens=screens, rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed', required=True, type=Path)
    parser.add_argument('phase', choices=('screen', 'score'))
    args = parser.parse_args()
    root = args.reviewed
    health, first = checked(root/'first', jobs())
    path = root/'screens.json'
    if args.phase == 'screen':
        screens = screen(first)
        with path.open('x') as stream:
            print(json.dumps(screens, indent=2), file=stream)
        requests = followups(first, screens)
        if requests:
            build(root/'retry', requests)
        print([(r['id'], [x[0] for x in r['requests']]) for r in requests])
    else:
        print(json.dumps(score(root, health, first, json.loads(path.read_text())), indent=2))


if __name__ == '__main__':
    main()
