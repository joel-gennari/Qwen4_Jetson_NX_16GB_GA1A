"""Run on an idle boost server under the live client guard."""
import hashlib
import json
from pathlib import Path
import signal
import sys
import time
import urllib.request

HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def request(path, data=None):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request('http://127.0.0.1:8094/'+path, body, {'Content-Type': 'application/json'})
    return HTTP.open(req, timeout=180)


def idle():
    with request('slots') as response:
        slot, = json.load(response)
    if slot['is_processing'] is not False or slot['n_ctx'] != 32768:
        raise RuntimeError('Check slot')


def collect(log, data):
    idle()
    offset = log.stat().st_size
    start = time.monotonic()
    observed = False
    answer = ''
    first = stop = timings = None
    with request('v1/chat/completions', data) as stream:
        for line in stream:
            if not line.startswith(b'data: '):
                continue
            if line.strip() == b'data: [DONE]':
                break
            event = json.loads(line[6:])
            if event.get('error'):
                raise RuntimeError('Model error')
            timings = event.get('timings') or timings
            for choice in event.get('choices', []):
                delta = choice.get('delta', {})
                if delta.get('reasoning') or delta.get('reasoning_content'):
                    observed = True
                answer += delta.get('content') or ''
                if first is None and answer.strip():
                    first = round(time.monotonic()-start, 5)
                stop = choice.get('finish_reason') or stop
    elapsed = round(time.monotonic()-start, 5)
    with log.open('rb') as stream:
        stream.seek(offset)
        routes = [line.split(b'qwen4_route=')[1].split()[0] for line in stream if b'qwen4_route=' in line]
    if (routes != [b'edits'] or observed != data['chat_template_kwargs']['enable_thinking']
            or not timings or timings['cache_n'] or stop not in ('stop', 'length')):
        raise RuntimeError('Check route, thinking, cache and stop')
    return answer, dict(budget=data.get('reasoning_budget_tokens', 0), observed=observed,
                        first_s=first, wall_s=elapsed, finish=stop, cached=0, route='edits',
                        prompt_sha256=digest(data['messages'][0]['content']), answer_sha256=digest(answer),
                        prompt_tokens=timings['prompt_n'], tokens=timings['predicted_n'],
                        generation_ms=timings['predicted_ms'], proposed=timings.get('draft_n', 0),
                        accepted=timings.get('draft_n_accepted', 0))


def deadline(*_):
    raise TimeoutError('Deadline reached')


def main(root):
    signal.signal(signal.SIGALRM, deadline)
    log = Path(Path('logs/latest').read_text().strip())
    with (root/'answers.private').open('x') as answers:
        for name, first_budget, data in json.loads((root/'requests.json').read_text()):
            signal.alarm(180)
            answer, row = collect(log, data)
            signal.alarm(0)
            print(json.dumps(answer), file=answers, flush=True)
            print(json.dumps(dict(name=name, first_budget=first_budget, **row)), flush=True)
    idle()


if __name__ == '__main__':
    main(Path(sys.argv[1]))
