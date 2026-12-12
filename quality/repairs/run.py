"""Guard this client with tune/monitor.py. Only three-letter patches leave memory."""
import argparse
import hashlib
import itertools
import json
import re
import time
import urllib.request

from tasks import TASKS, prompt

BUDGETS = (0,512,1536)


def schedule(repeat):
    orders = list(itertools.permutations(BUDGETS))
    for i,name in enumerate(TASKS):
        order = orders[i % len(orders)]
        for budget in (order[::-1] if repeat else order):
            yield name, budget


def measure(stream, start):
    observed = False
    answer = ''
    first = finish = timing = None
    for line in stream:
        if not line.startswith(b'data: '):
            continue
        if line.strip() == b'data: [DONE]':
            break
        event = json.loads(line[6:])
        if event.get('error'):
            raise RuntimeError('Server error')
        timing = event.get('timings') or timing
        for choice in event.get('choices', []):
            delta = choice.get('delta', {})
            if delta.get('reasoning_content') or delta.get('reasoning'):
                observed = True
            answer += delta.get('content') or ''
            if first is None and answer.strip():
                first = round(time.monotonic()-start, 3)
            finish = choice.get('finish_reason') or finish
    answer = answer.strip()
    if not timing or not finish:
        raise RuntimeError('Incomplete response')
    return dict(patch=answer if re.fullmatch('[ABC]{3}', answer) else None,
                observed=observed, finish=finish, first_s=first,
                wall_s=round(time.monotonic()-start,3), generated=timing['predicted_n'],
                prompt_tokens=timing['prompt_n'])


def ask(text, budget):
    payload = dict(model='qwen4', messages=[dict(role='user', content=text)],
                   stream=True, temperature=0, seed=1, cache_prompt=False, max_tokens=3072,
                   chat_template_kwargs={'enable_thinking': bool(budget)})
    if budget:
        payload['reasoning_budget_tokens'] = budget
    request = urllib.request.Request('http://127.0.0.1:8094/v1/chat/completions',
        json.dumps(payload).encode(), {'Content-Type':'application/json'})
    local = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    start = time.monotonic()
    with local.open(request, timeout=240) as stream:
        return measure(stream, start)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['probe','first','repeat'])
    args = parser.parse_args()
    if args.phase == 'probe':
        for budget in BUDGETS:
            row = ask('Reply only with the letters ABC in that order, no explanation.', budget)
            print(json.dumps(dict(budget=budget, **row)), flush=True)
            if row['observed'] != bool(budget) or row['patch'] != 'ABC':
                raise SystemExit('Check thinking support')
        return
    for name,budget in schedule(args.phase == 'repeat'):
        text = prompt(name)
        row = ask(text,budget)
        print(json.dumps(dict(task=name, budget=budget, phase=args.phase,
                              sha256=hashlib.sha256(text.encode()).hexdigest(), **row)), flush=True)


if __name__ == '__main__':
    main()
