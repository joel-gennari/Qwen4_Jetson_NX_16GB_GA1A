"""Measure both requirements checks, saving visible text only to private storage."""
import io
import json
from pathlib import Path
import signal
import sys

import clarification
import early
from problems import tasks
from short import call, payload
from transport import deadline, idle


def run(root):
    signal.signal(signal.SIGALRM, deadline)
    with (root/'plans.private').open('x') as out:
        for i, (name, prompt) in enumerate(tasks()):
            for module in (clarification, early)[::1 if i % 2 == 0 else -1]:
                row = dict(name=name, planner=module.__name__)

                def post(endpoint, data):
                    data['cache_prompt'] = False
                    text, metrics = call(data)
                    row.update(metrics)
                    print(json.dumps(text), file=out, flush=True)
                    delta = dict(content=text, reasoning=row['thought'])
                    event = dict(choices=[dict(delta=delta, finish_reason=row['finish'])])
                    return io.BytesIO(b'data: ' + json.dumps(event).encode() + b'\n')

                try:
                    check = module.inspect(payload(prompt, False)['messages'], post)
                    row.update(asked=bool(check['ask']), proposed=bool(check.get('assumption')))
                except ValueError:
                    if 'finish' not in row:
                        raise
                    row.update(invalid=True)
                print(json.dumps(row), flush=True)
    idle()


if __name__ == '__main__':
    run(Path(sys.argv[1]))
