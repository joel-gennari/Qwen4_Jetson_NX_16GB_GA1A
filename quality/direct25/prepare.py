"""Render private Jetson inputs with previously qualified generation settings."""
import json
from pathlib import Path
import sys

from quality.budget21.run import payload
from quality.direct25.client import digest

OLD = Path('results/2026-12-13/lab-23')


def read(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def history(root):
    jobs = read(root/'next.jsonl')[-2:]
    refs = read(OLD/'search/next.jsonl')[-2:]
    for job, ref in zip(jobs, refs, strict=True):
        if (job['name'], digest(job['text'])) != (ref['name'], ref['prompt_sha256']):
            raise ValueError('Changed correction')
        yield job['name'], payload(job['text'], 512)


if __name__ == '__main__':
    if len(sys.argv) == 2:
        rows = history(Path(sys.argv[1]))
    else:
        from quality.direct25.cases import fresh
        rows = fresh()
    print(json.dumps(list(rows)))
