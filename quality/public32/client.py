"""Guarded benchmark with no tools, tests, or grade-based retries."""
import hashlib
import json
from pathlib import Path
import signal
import sys

import answer_check
import clarification
from short import call, payload
from transport import deadline, idle

TASKS = '638fe57b534cd17e843fac9875942942d6808111ef083c6935d5bab2524863fc'
REVIEW = (18, 59, 109, 119, 129, 154)


def run(root):
    data = (root/'tasks.json').read_bytes()
    if hashlib.sha256(data).hexdigest() != TASKS:
        raise ValueError('Changed prompts')
    signal.signal(signal.SIGALRM, deadline)
    with (root/'answers.private').open('x') as f:
        def send(stage, body):
            answer, row = call(body)
            if stage == 'check':
                try:
                    if row['finish'] != 'stop' or not row['thought']:
                        raise ValueError()
                    row['decision'] = 'ask' if clarification.parse(answer)['ask'] else 'clear'
                except ValueError:
                    row['decision'] = 'invalid'
            print(json.dumps(answer), file=f, flush=True)
            print(json.dumps(dict(row, id=index, stage=stage)), flush=True)
            return row.get('decision') if stage == 'check' else answer

        for pos, task in enumerate(json.loads(data)):
            index, text = task['id'], task['prompt']
            raw = payload(text, False)
            if pos % 2 == 0:
                send('raw', raw)
            plan = clarification.planning(raw['messages'])
            plan['cache_prompt'] = False
            decision = send('check', plan)
            if decision != 'invalid':
                detail = 'Use the requirements exactly as given.' if decision == 'ask' else ''
                problem = clarification.confirmed(text, detail)
                answer = send('warm', payload(problem, True))
                if index in REVIEW and answer.strip():
                    review = payload(answer_check.prompt(problem, answer), False)
                    review.update(max_tokens=2560, presence_penalty=1.5)
                    send('review', review)
            if pos % 2:
                send('raw', raw)
    idle()


if __name__ == '__main__':
    run(Path(sys.argv[1]))
