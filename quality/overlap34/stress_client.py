"""Warm-cache correction stress test with non-sensitive fixed input."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import signal
import sys
from time import monotonic, sleep
from unittest.mock import patch

import server
from transport import deadline, idle, digest


def probe(n, active, private):
    question = ('Return only the numeric ID for the print queue. The handbook specifies Jade, '
                'the release ticket specifies Coral, and neither has priority. Ignore the padding.')
    fixed = 'Jade = 119\nPadding:' + ' x'*n + '\nCoral = 842'
    chat = server.Chat(None)
    job = dict(question=question, fixed=fixed, mode='off', check_task=True, think='short')
    events = []
    original = server.post

    def cold(path, data):
        if path == 'v1/chat/completions':
            data['cache_prompt'] = False
        return original(path, data)

    row = dict(n=n, active=active)
    with patch.object(server, 'post', side_effect=cold):
        try:
            chat.action(dict(job, op='prepare', draft_ahead=True), events.append)
        except ValueError:
            return dict(row, error='check')
    plan = events[-1]['understanding']
    print(json.dumps(plan), file=private, flush=True)
    rule = plan.get('assumption', '').lower()
    options = [(key, code) for key, code in [('Jade', '119'), ('Coral', '842')]
               if key.lower() not in rule and code not in rule]
    row.update(plan_s=events[-1]['elapsed'], plan_sha256=digest(rule))
    if len(options) != 1:
        return dict(row, error='unclear')
    job['ticket'] = events[-1]['ticket']
    choice, expected = options[0]
    detail = 'Use the ' + choice + ' queue.'
    with ThreadPoolExecutor(1) as pool:
        provisional = []
        start = monotonic()
        if active:
            pending = pool.submit(chat.action, dict(job, op='draft'), provisional.append)
        sleep(max(0, start+.5-monotonic()))
        decision = monotonic()
        if active:
            chat.action(dict(op='discard', ticket=job['ticket']), events.append)
            pending.result()
            if provisional not in ([{'ready': False}], [{'ready': True}]):
                raise RuntimeError('Early release')
        row['cancel_s'] = round(monotonic()-decision, 4)
        if chat.history or chat.transcript:
            raise RuntimeError('Unconfirmed history')
        chat.action(dict(job, op='confirm', detail=detail), events.append)
        row['wait_s'] = round(monotonic()-decision, 4)
    done = events[-1]
    answer = chat.history[-1]['content']
    if done['draft_reused'] or chat.history[0]['content'] != server.clarification.confirmed(
            server.clarification.original(question, fixed), detail):
        raise RuntimeError('Unexpected draft or changed input')
    print(json.dumps(answer), file=private, flush=True)
    return dict(row, cache=done['cached'], prompt=done['prompt'], target=expected, finish=done['done'],
                correct=answer.strip() == expected, thought=done['thought'], answer_sha256=digest(answer))


if __name__ == '__main__':
    signal.signal(signal.SIGALRM, deadline)
    with (Path(sys.argv[1])/'stress.private').open('x') as out:
        for i, size in enumerate((900, 1850, 2900)):
            for active in (False, True)[::1 if i % 2 == 0 else -1]:
                idle()
                signal.alarm(240)
                print(json.dumps(probe(size, active, out)), flush=True)
                signal.alarm(0)
    idle()
