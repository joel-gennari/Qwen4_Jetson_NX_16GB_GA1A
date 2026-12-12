"""Guarded single-line retry study. Do not send hidden checks to the model."""
import json
from pathlib import Path
import signal

from quality.repair18 import run


def body(text, arm):
    data = dict(run.payload(text, 'off'), presence_penalty=1.5, max_tokens=128)
    if arm == 'examples':
        data['stop'] = ['\n']
    elif arm != 'plain':
        raise ValueError('Unknown arm')
    return data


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
                                  newline_stop='stop' in data)), flush=True)


if __name__ == '__main__':
    main()
