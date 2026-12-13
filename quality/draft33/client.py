"""Private proposal smoke test on idle 32K boost. Never execute a response."""
import io
import json
from pathlib import Path
import re
import signal
import sys

import clarification
import early
from short import call, payload
from transport import deadline, idle

TASKS = [
    ('theme', 'Return only the integer theme ID for the login page. The design brief requires Cedar while the release ticket requires Birch. Neither has priority. Cedar is 43 and Birch is 76.', ('Cedar', 'Birch'), ('43', '76')),
    ('region', 'Return only the numeric region code for the new queue. Operations says North while engineering says South. The choice is still unresolved. North has code 82 and South has code 35.', ('North', 'South'), ('82', '35')),
    ('mode', 'Return only the integer ID of the export mode. The client requested Compact and the owner requested Verbose. We have not decided which to use. Compact has ID 24 and Verbose has ID 97.', ('Compact', 'Verbose'), ('24', '97')),
    ('control', 'Return only the integer ID of the active template. Use Maple. Maple has ID 67 and Aspen has ID 31.', (), ()),
]


def choice(rule, labels, values):
    found = [i for i, pair in enumerate(zip(labels, values))
             if any(re.search(r'\b' + word + r'\b', rule, re.I) for word in pair)]
    return found[0] if len(found) == 1 else None


def run(root):
    signal.signal(signal.SIGALRM, deadline)
    with (root/'answers.private').open('x') as f:
        for name, text, labels, values in TASKS:
            def send(stage, body):
                answer, row = call(body)
                print(json.dumps(answer), file=f, flush=True)
                print(json.dumps(dict(row, name=name, stage=stage)), flush=True)
                return answer, row

            def post(endpoint, body):
                # Forward existing guarded collector's visible text, stop and signal
                # to the real planner parser without retaining hidden content.
                body['cache_prompt'] = False
                answer, row = send('check', body)
                delta = dict(content=answer, reasoning=row['thought'])
                event = dict(choices=[dict(delta=delta, finish_reason=row['finish'])])
                return io.BytesIO(b'data: ' + json.dumps(event).encode() + b'\n')

            try:
                plan = early.inspect(payload(text, False)['messages'], post)
            except ValueError as exc:
                if not str(exc).startswith(('Incomplete task check', 'Task check did not finish')):
                    raise
                continue
            rule = plan.get('assumption', '')
            index = choice(rule, labels, values)
            if index is None:
                continue
            other = 'Use ' + labels[1-index] + '.'
            for stage, detail in [('proposal', rule), ('override', other)]:
                send(stage, payload(clarification.confirmed(text, detail), True))
    idle()


if __name__ == '__main__':
    run(Path(sys.argv[1]))
