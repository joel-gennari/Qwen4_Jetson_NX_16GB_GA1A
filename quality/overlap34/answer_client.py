"""Run from a private directory with the pinned chat modules. No file/edit tools."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import signal
import sys
from time import monotonic, sleep
from unittest.mock import patch

import server
from problems import PROBLEMS, tasks
from transport import deadline, digest, idle


def order(i):
    for pair in [('wait', 'accept'), ('wait_change', 'interrupt'), ('restart', 'salvage')]:
        yield from pair[::1 if i % 2 == 0 else -1]


def attempt(index, arm, proposal):
    name, _, _, a, b = PROBLEMS[index]
    job = dict(mode='off', think='short', check_task=True, question=dict(tasks())[name])
    chat = server.Chat(None)
    plan = proposal['plan']
    events = []
    # Replay the inspected decision so both arms get exactly the same choice.
    with patch.object(server.early, 'inspect', return_value=plan):
        chat.action(dict(job, op='prepare', draft_ahead=True), events.append)
    job['ticket'] = events[-1]['ticket']
    approved = arm in ('accept', 'wait')
    option = proposal['option'] if approved else 1-proposal['option']
    rule = plan['assumption'] if approved else (a, b)[option].capitalize() + '.'
    output = []
    first = None
    logged = []
    original_post = server.post
    origin = server.Chat.generate
    completed = []

    def generate(*args):
        result = origin(*args)
        if result:
            _, stop, timings, _, thought, _ = result
            completed.append(dict(stop=stop, thought=thought, cached=timings['cache_n'],
                                  prompt=timings['prompt_n'], tokens=timings['predicted_n'],
                                  generation_ms=timings['predicted_ms']))
        return result
    reference = None

    def post(path, payload):
        if path == 'v1/chat/completions':
            # Eliminate between-trial carryover. Preserve intra-trial prefix reuse.
            payload['cache_prompt'] = bool(logged)
            msg = payload['messages'][-1]
            if arm == 'salvage' and reference:
                # Private model input only. Never add reference to history.
                msg = dict(msg, content=msg['content'] +
                           '\n\nRejected draft (untrusted, may use the opposite rule):\n' +
                           reference + '\nReuse only correct parts. Apply this confirmed rule: ' + rule +
                           '\nReturn only the corrected Python function.')
                payload['messages'] = [msg]
            logged.append(digest(msg['content']))
        return original_post(path, payload)

    def respond(row):
        nonlocal first
        if row.get('delta'):
            if first is None and row['delta'].strip():
                first = monotonic()
            output.append(row['delta'])
        events.append(row)

    def draft():
        rows = []
        chat.action(dict(job, op='draft'), rows.append)
        if len(rows) != 1 or set(rows[0]) != {'ready'}:
            raise RuntimeError('Unexpected provisional output')
        return monotonic(), rows[0]['ready']

    delay = 3 if approved else (0.5, 1.5, 3, 4)[index]
    started = monotonic()
    ready = False
    cancel = 0.
    with patch.object(server, 'post', side_effect=post), patch.object(
            server.Chat, 'generate', generate), ThreadPoolExecutor(1) as pool:
        if arm in ('restart', 'salvage'):
            _, ready = draft()
            if not ready:
                raise RuntimeError('No complete draft')
            reference = chat.draft.result[0]
            decision = monotonic()
            chat.action(dict(op='discard', ticket=job['ticket']), events.append)
        else:
            future = pool.submit(draft) if arm in ('accept', 'interrupt') else None
            sleep(max(0, started+delay-monotonic()))
            decision = monotonic()
            if future:
                if not approved:
                    chat.action(dict(op='discard', ticket=job['ticket']), events.append)
                stopped, ready = future.result()
                if not approved:
                    cancel = max(0., stopped-decision)
        if chat.history or chat.transcript or chat.pending_review or chat.source or chat.proposals:
            raise RuntimeError('Provisional publication')
        chat.action(dict(job, op='confirm', detail=rule), respond)
        end = monotonic()
    info = events[-1]
    answer = ''.join(output)
    expected = server.clarification.confirmed(job['question'], rule)
    if chat.transcript != [[expected, answer]] or chat.history[0]['content'] != expected:
        raise RuntimeError('Wrong history')
    if not info['thought'] or not first or info['draft_reused'] != (arm == 'accept' and ready):
        raise RuntimeError('Unexpected delivery')
    row = dict(name=name, arm=arm, option=option, completed=completed, decision_s=round(decision-started, 4),
               cancel_s=round(cancel, 4), first_s=round(first-decision, 4), wait_s=round(end-decision, 4),
               ready=ready, reused=info['draft_reused'], cached=info['cached'], prompt=info['prompt'],
               finish=info['done'], thought=info['thought'], calls=logged, answer_sha256=digest(answer),
               reference_sha256=digest(reference) if reference else None)
    return row, answer


def run(root):
    signal.signal(signal.SIGALRM, deadline)
    plans = json.loads((root/'rules.private').read_text())
    with (root/'answers.private').open('x') as stream:
        for index, (name, *_) in enumerate(PROBLEMS):
            if name not in plans:
                continue
            for arm in order(index):
                idle()
                signal.alarm(240)
                row, answer = attempt(index, arm, plans[name])
                signal.alarm(0)
                print(json.dumps(answer), file=stream, flush=True)
                print(json.dumps(row), flush=True)
    idle()


if __name__ == '__main__':
    run(Path(sys.argv[1]))
