"""Collect fresh correction attempts, retaining only final synthetic answers privately."""
import json
from pathlib import Path
import signal

from quality.repair18 import run
from quality.round19 import thinking

BUDGETS = (0, 256, 512)
LIMIT = 1536


def payload(text, budget):
    if budget not in BUDGETS:
        raise ValueError('Unknown budget')
    if budget:
        return dict(thinking.short(text), reasoning_budget_tokens=budget)
    return dict(run.payload(text, 'off'), presence_penalty=1.5, max_tokens=LIMIT)


def main():
    out = Path(__file__).resolve().parents[2]
    log = Path(Path('logs/latest').read_text().strip())
    run.probe()
    signal.signal(signal.SIGALRM, run.deadline)
    with (out/'answers.private').open('x') as answers:
        for line in (out/'requests.jsonl').read_text().splitlines():
            job = json.loads(line)
            text = job.pop('text')
            budget = job['budget']
            data = payload(text, budget)
            collect = thinking.collect if budget else run.collect
            signal.alarm(90)
            try:
                answer, result = collect(data, log)
            finally:
                signal.alarm(0)
            print(json.dumps(answer), file=answers, flush=True)
            print(json.dumps(dict(**job, prompt_sha256=run.digest(text), limit=LIMIT, **result)), flush=True)


if __name__ == '__main__':
    main()
