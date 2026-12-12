"""Prepare synthetic public requests locally, collect private outputs on the Jetson."""
import hashlib
import json
from pathlib import Path
import signal
import sys
import time
import urllib.request

LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def jobs():
    from quality.loop20.cases import TASKS
    from quality.round19.assist import request
    for name, params, spec, _, visible, _ in TASKS:
        yield name, request(dict(name=name, parameters=params.split(', '), spec=spec, examples=visible))


def deadline(*_):
    raise TimeoutError('Generation deadline')


def collect(prefix, block, passes):
    signal.signal(signal.SIGALRM, deadline)
    requests = json.loads(Path(__file__).with_name('requests.json').read_text())
    if len(requests) != 12 or block not in range(3) or passes not in (1, 2, 3):
        raise ValueError('Unexpected schedule')
    with open(prefix+'.private', 'x') as answers:
        for name, data in requests[block*4:block*4+4]:
            url = 'http://127.0.0.1:18094/v1/chat/completions'
            req = urllib.request.Request(url, json.dumps(data).encode(), {'Content-Type':'application/json'})
            start = time.monotonic()
            final = ''
            first = stop = timing = None
            signal.alarm(90)
            with LOCAL.open(req, timeout=90) as stream:
                for line in stream:
                    if not line.startswith(b'data: '):
                        continue
                    if line.strip() == b'data: [DONE]':
                        break
                    event = json.loads(line[6:])
                    if event.get('error'):
                        raise RuntimeError('Stream error')
                    timing = event.get('timings') or timing
                    for choice in event.get('choices', []):
                        delta = choice.get('delta', {})
                        if delta.get('reasoning_content') or delta.get('reasoning'):
                            raise RuntimeError('Unexpected thinking')
                        final += delta.get('content') or ''
                        if first is None and final.strip():
                            first = round(time.monotonic()-start, 4)
                        stop = choice.get('finish_reason') or stop
            signal.alarm(0)
            elapsed = round(time.monotonic()-start, 4)
            if not timing or timing.get('cache_n') != 0 or stop not in ('length', 'stop'):
                raise RuntimeError('Unexpected timing, cache or stop')
            print(json.dumps(final), file=answers, flush=True)
            row = dict(name=name, passes=passes, block=block, finish=stop, first_s=first, wall_s=elapsed,
                       prompt_sha256=digest(data['messages'][0]['content']), answer_sha256=digest(final),
                       tokens=timing['predicted_n'], generation_ms=timing['predicted_ms'],
                       prompt_tokens=timing['prompt_n'], cached=timing['cache_n'])
            print(json.dumps(row), flush=True)


if __name__ == '__main__':
    if len(sys.argv) == 1:
        print(json.dumps(list(jobs())))
    else:
        collect(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
