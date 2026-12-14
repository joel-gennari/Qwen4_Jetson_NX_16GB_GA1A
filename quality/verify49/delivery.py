"""Use actual clients to check the small formatting reminder without a selector."""
import json
from pathlib import Path
import sys

from quality.adaptive47.prepare import manifest
from quality.design48.bench import digest
from quality.design48.collect import guard
from . import live
from .format_bank import CASES, grade


def jobs():
    paths = {'css_delay': 'browser', 'html_units': 'editor',
             'css_frame': 'editor', 'html_brand': 'browser'}
    return [dict(id=c['id'], question=c['question'], path=paths[c['id']])
            for c in CASES if c['id'] in paths]


def prepare(root):
    live.prepare(root)
    (root/'jobs.json').write_text(json.dumps(jobs(), indent=2))
    (root/'client.py').rename(root/'helpers.py')
    (root/'client.py').write_text('''import json
import time
from helpers import ROOT, server, api, traced, calls, idle, hashlib
from specialists import FORMAT_REMINDER

server.post = traced
with (ROOT/'answers.private').open('x') as out:
    for job in json.loads((ROOT/'jobs.json').read_text()):
        start = time.monotonic()
        calls.clear()
        q = job['question']
        if job['path'] == 'browser':
            chat = server.Chat(None)
            events = []
            args = dict(question=q, mode='off', check_task=True, think='short')
            chat.action(dict(op='prepare', draft_ahead=True, **args), events.append)
            check = events[-1]
            answer, finish = '', 'asked'
            if not check.get('check_failed') and not check['understanding']['ask']:
                chat.action(dict(op='confirm', ticket=check['ticket'], **args), events.append)
                answer, finish = chat.transcript[-1][1], events[-1]['done']
                if FORMAT_REMINDER in str(chat.history):
                    raise ValueError('Reminder persisted in chat')
        else:
            answer, finish, _, _, _ = api(q, False)
        matched = (len(calls) == 2 and FORMAT_REMINDER not in str(calls[0])
                   and calls[-1]['messages'][-1]['content'] == q + '\\n\\n' + FORMAT_REMINDER)
        print(json.dumps(answer), file=out, flush=True)
        print(json.dumps(dict(id=job['id'], path=job['path'], calls=len(calls),
                              wall_s=round(time.monotonic()-start, 4), matched=matched, finish=finish,
                              answer_sha256=hashlib.sha256(answer.encode()).hexdigest())), flush=True)
idle()
''')
    manifest(root)


def report(root):
    limits = guard(root)
    rows, answers = [[json.loads(s) for s in (root/name).read_text().splitlines()]
                     for name in ('rows.jsonl', 'answers.private')]
    if not len(rows) == len(answers) == len(jobs()):
        raise ValueError('Missing result')
    for job, row, answer in zip(jobs(), rows, answers):
        if (digest(answer) != row['answer_sha256'] or row['id'] != job['id']
                or row['path'] != job['path']):
            raise ValueError('Unmatched delivery')
        case = next(c for c in CASES if c['id'] == job['id'])
        row['failures'] = grade(case, answer) if row['finish'] == 'stop' else [row['finish']]
    return dict(guard=limits, rows=rows)


if __name__ == '__main__':
    root = Path(sys.argv[2])
    if sys.argv[1] == 'prepare':
        prepare(root)
    else:
        print(json.dumps(report(root), indent=2))
