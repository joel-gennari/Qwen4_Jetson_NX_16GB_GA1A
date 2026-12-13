"""Live Jetson client. Stage with the pinned Round 27 and 31 modules, never with tests."""
import json
from pathlib import Path
import signal
import sys

import clarification
from short import call, payload
from transport import deadline, idle
from workflow import generate


def run(root):
    signal.signal(signal.SIGALRM, deadline)
    jobs = json.loads((root / 'jobs.json').read_text())
    with (root / 'answers.private').open('x') as out:
        for index, job in enumerate(jobs):
            def send(arm, stage, text, budget=512):
                body = payload(text, arm == 'B' and stage == 'answer')
                if stage == 'check':
                    body = clarification.planning(payload(job['problem'], False)['messages'])
                    body['cache_prompt'] = False
                    assert body['messages'][0]['content'] == text
                elif stage == 'plan':
                    body['max_tokens'] = 1024
                else:
                    body['reasoning_budget_tokens'] = budget
                answer, row = call(body)
                print(json.dumps(answer), file=out, flush=True)
                print(json.dumps(dict(row, id=job['id'], arm=arm, stage=stage,
                                      budget=body['reasoning_budget_tokens'])), flush=True)
                if not row['thought']:
                    raise ValueError('No reasoning signal')
                return answer, row['finish']

            if 'requests' in job:
                for arm, text, budget in job['requests']:
                    send(arm, 'answer', text, budget)
            else:
                generate(index, job['problem'], job['external'], send, clarification)
    idle()


if __name__ == '__main__':
    run(Path(sys.argv[1]))
