"""Guarded synthetic inference only. Receives no grades, examples or grader."""
import json
from pathlib import Path
import signal
import sys

from short import call, payload
from transport import deadline, idle


def run(root):
    signal.signal(signal.SIGALRM, deadline)
    with (root/'answers.private').open('x') as output:
        for item in json.loads((root/'jobs.json').read_text()):
            for key, prompt, limit in item['requests']:
                body = payload(prompt, False)
                body['max_tokens'] = limit
                if limit == 12:
                    body.pop('reasoning_budget_tokens')
                    body['chat_template_kwargs'] = {'enable_thinking': False}
                answer, row = call(body)
                print(json.dumps(answer), file=output, flush=True)
                print(json.dumps(dict(row, id=item['id'], arm=key, limit=limit)), flush=True)
    idle()


if __name__ == '__main__':
    run(Path(sys.argv[1]))
