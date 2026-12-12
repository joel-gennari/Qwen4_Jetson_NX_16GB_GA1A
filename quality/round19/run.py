"""Guarded collection. Only the final synthetic responses go in the private file."""
import json
from pathlib import Path
import signal

from quality.repair18 import run


def body(text, arm):
    limits = {'plain': 128, 'examples': 128, 'rewrite': 384, 'patch': 512, 'repeat': 512}
    request = dict(run.payload(text, 'off'), presence_penalty=1.5, max_tokens=limits[arm])
    if arm == 'examples':
        request['stop'] = ['\n']
    return request


def main():
    out = Path(__file__).resolve().parents[2]
    log = Path(Path('logs/latest').read_text().strip())
    run.probe()
    signal.signal(signal.SIGALRM, run.deadline)
    with (out/'answers.private').open('x') as answers:
        for line in (out/'requests.jsonl').read_text().splitlines():
            job = json.loads(line)
            text = job.pop('text')
            data = body(text, job['arm'])
            signal.alarm(90)
            try:
                answer, result = run.collect(data, log)
            finally:
                signal.alarm(0)
            print(json.dumps(answer), file=answers, flush=True)
            print(json.dumps(dict(**job, prompt_sha256=run.digest(text), **result,
                                  limit=data['max_tokens'])), flush=True)


if __name__ == '__main__':
    main()
