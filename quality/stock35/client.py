"""Run on a private, isolated loopback model under the live guard."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import signal
import sys
from time import monotonic, sleep
import urllib.request

import answer_check
import clarification
import early
from tasks import TASKS

BASE = 'http://127.0.0.1:18094/'
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def payload(text, cache=False):
    return dict(model='qwen4', messages=[dict(role='user', content=text)], temperature=0,
                seed=1, stream=True, max_tokens=3072, cache_prompt=cache,
                chat_template_kwargs={'enable_thinking': True}, reasoning_budget_tokens=512)


def request(path, body=None):
    data = json.dumps(body).encode() if body else None
    return HTTP.open(urllib.request.Request(BASE+path, data, {'Content-Type': 'application/json'}), timeout=210)


def generate(body, log, cancel=None):
    start = monotonic()
    offset = log.stat().st_size
    observed = False
    first = stop = timing = None
    parts = []
    with request('v1/chat/completions', body) as stream:
        for raw in stream:
            if cancel and cancel.is_set():
                return
            if not raw.startswith(b'data: '):
                continue
            if raw.strip() == b'data: [DONE]':
                break
            obj = json.loads(raw[6:])
            if obj.get('error'):
                raise RuntimeError('Server error')
            timing = obj.get('timings') or timing
            for choice in obj.get('choices', []):
                delta = choice.get('delta', {})
                if delta.get('reasoning') or delta.get('reasoning_content'):
                    observed = True
                text = delta.get('content') or ''
                if text.strip() and first is None:
                    first = round(monotonic()-start, 5)
                parts.append(text)
                stop = choice.get('finish_reason') or stop
    wall = monotonic()-start
    with log.open('rb') as file:
        file.seek(offset)
        routes = [line.split(b'qwen4_route=')[1].split()[0].decode() for line in file if b'qwen4_route=' in line]
    if not timing or stop not in ('length', 'stop') or (not body['cache_prompt'] and timing['cache_n']):
        raise ValueError('Invalid telemetry')
    output = ''.join(parts)
    metrics = {k:timing[k] for k in ('cache_n', 'prompt_n', 'prompt_ms', 'predicted_ms', 'predicted_n')}
    return output, dict(metrics, wall_s=round(wall, 5), thought=observed, finish=stop, first_s=first,
                        draft_n=timing.get('draft_n', 0), routes=routes,
                        prompt_sha256=digest(body['messages'][0]['content']), answer_sha256=digest(output))


def run(root, engine, block, log):
    import io
    import threading
    with request('slots') as stream:
        slot, = json.load(stream)
    if slot['is_processing'] or slot['n_ctx'] != 32768:
        raise RuntimeError('Slot')
    with (root/f'{engine}{block}.private').open('x') as answers:
        for name, text, detail in TASKS[4*block:4*block+4]:
            def send(stage, body):
                signal.alarm(240)
                answer, row = generate(body, log)
                signal.alarm(0)
                if engine == 'stock' and (row['draft_n'] or row['routes']):
                    raise RuntimeError('Unexpected optimizations')
                if engine == 'boost' and len(row['routes']) != 1:
                    raise RuntimeError('Check route')
                if stage == 'raw' and not row['thought']:
                    raise RuntimeError('Thinking absent')
                print(json.dumps(answer), file=answers, flush=True)
                print(json.dumps(dict(row, name=name, engine=engine, block=block, stage=stage)), flush=True)
                return answer, row

            send('raw', payload(text))
            if detail:
                send('specified', payload(clarification.confirmed(text, detail)))
            if engine != 'boost':
                continue

            def post(endpoint, body):
                body['cache_prompt'] = False
                answer, row = send('check', body)
                delta = dict(content=answer, reasoning=row['thought'])
                event = dict(choices=[dict(delta=delta, finish_reason=row['finish'])])
                return io.BytesIO(b'data: ' + json.dumps(event).encode() + b'\n')

            try:
                check = early.inspect(payload(text)['messages'], post)
            except ValueError as error:
                if not str(error).startswith(('Incomplete task check', 'Task check did not finish')):
                    raise
                print(json.dumps(dict(name=name, stage='decision', decision='invalid', delay_s=0)), flush=True)
                continue
            problem = text
            start = monotonic()
            proposed = check.get('assumption')
            if check['ask']:
                problem = clarification.confirmed(text, detail or 'Use the requirements exactly as given.')
                with ThreadPoolExecutor(1) as pool:
                    if proposed:
                        cancel = threading.Event()
                        draft = payload(clarification.confirmed(text, proposed), True)
                        future = pool.submit(generate, draft, log, cancel)
                    sleep(max(0, 3+start-monotonic()))
                    if proposed:
                        cancel.set()
                        future.result()
            print(json.dumps(dict(name=name, stage='decision', decision='ask' if check['ask'] else 'clear',
                                  provisional=bool(proposed), delay_s=round(monotonic()-start, 5))), flush=True)
            answer, result = send('checked', payload(problem, True))
            if answer.strip():
                review = payload(answer_check.prompt(problem, answer))
                review.update(max_tokens=2560, presence_penalty=1.5)
                send('review', review)


if __name__ == '__main__':
    def deadline(*_):
        raise TimeoutError('Model deadline')

    signal.signal(signal.SIGALRM, deadline)
    run(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), Path(sys.argv[4]))
