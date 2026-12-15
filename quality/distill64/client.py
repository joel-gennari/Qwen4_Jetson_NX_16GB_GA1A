"""Guarded synthetic-only trial. Do not persist reasoning or execute replies."""
import json
from pathlib import Path
import signal
import sys

from short import call
from transport import deadline, idle
from workflow import fingerprint, run


def main(root):
    signal.signal(signal.SIGALRM, deadline)
    with (root/'answers.private').open('x') as out:
        for job in json.loads((root/'jobs.json').read_text()):
            def send(stage, body):
                text, row = call(body)
                if not row['thought']:
                    raise ValueError('Missing thinking signal')
                row.update(id=job['id'], stage=stage, prompt_sha256=fingerprint(body),
                           budget=body['reasoning_budget_tokens'])
                print(json.dumps(text), file=out, flush=True)
                print(json.dumps(row), flush=True)
                return text, row['finish']
            run(job, send)
    idle()


if __name__ == '__main__':
    main(Path(sys.argv[1]))
