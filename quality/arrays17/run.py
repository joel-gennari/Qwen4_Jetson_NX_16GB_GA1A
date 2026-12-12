"""Synthetic quality requests on the verified idle Jetson. Invoke under live guard."""
import hashlib
import json
from pathlib import Path
import signal
import time

from quality.arrays17.cases import CASES
from quality.effort.trial import payload, probe, read, request


def schedule():
    for i, (name, category, prompt, _) in enumerate(CASES):
        for arm in (('low', 'off') if i % 2 else ('off', 'low')):
            yield name, category, prompt, arm


def body(prompt, arm):
    return dict(payload(prompt, arm), presence_penalty=1.5)


def measure(stream, start):
    observed = False
    final = ''
    first = finish = timings = None
    for line in stream:
        if not line.startswith(b'data: '):
            continue
        if line.strip() == b'data: [DONE]':
            break
        event = json.loads(line[6:])
        if event.get('error'):
            raise RuntimeError('Model stream error')
        timings = event.get('timings') or timings
        for choice in event.get('choices', []):
            delta = choice.get('delta', {})
            observed |= bool(delta.get('reasoning_content') or delta.get('reasoning'))
            final += delta.get('content') or ''
            if first is None and final.strip():
                first = round(time.monotonic() - start, 4)
            finish = choice.get('finish_reason') or finish
    wall = round(time.monotonic() - start, 4)
    if finish not in ('stop', 'length') or not timings or timings.get('cache_n') != 0:
        raise ValueError('Unexpected stop, missing timings or cached prompt')
    try:
        value = json.loads(final)
        valid = type(value) is list and all(type(n) is int for n in value)
    except (ValueError, RecursionError):
        valid = False
    return dict(finish=finish, observed=observed, first_s=first, wall_s=wall,
                values=value if valid else None, generated=timings['predicted_n'],
                generation_ms=timings['predicted_ms'], cached=timings['cache_n'],
                prompt_tokens=timings['prompt_n'])


def deadline(*_):
    raise TimeoutError('90-second request deadline')


def idle():
    slots = read('slots')
    if len(slots) != 1 or slots[0]['is_processing'] is not False:
        raise RuntimeError('Model is busy')


def main():
    log = Path(Path('logs/latest').read_text().strip())
    probe()
    idle()
    pid = int(Path('logs/server.pid').read_text())
    maps = Path(f'/proc/{pid}/maps').read_text()
    for line in Path('boost.sha256').read_text().splitlines():
        path = line.split()[1]
        if '.so' in path and str(Path(path).resolve()) not in maps:
            raise RuntimeError('Missing boost library')
    signal.signal(signal.SIGALRM, deadline)
    for name, category, prompt, arm in schedule():
        idle()
        data = body(prompt, arm)
        rendered = read('apply-template', data)['prompt']
        if f'Reasoning effort is set to {arm}.' not in rendered:
            raise RuntimeError('Unexpected reasoning header')
        offset = log.stat().st_size
        start = time.monotonic()
        signal.alarm(90)
        try:
            with request('v1/chat/completions', data) as stream:
                result = measure(stream, start)
        finally:
            signal.alarm(0)
        with log.open('rb') as f:
            f.seek(offset)
            routes = [s.split(b'qwen4_route=')[1].split()[0] for s in f if b'qwen4_route=' in s]
        if len(routes) != 1 or routes[0] not in (b'coding', b'edits'):
            raise RuntimeError('Ambiguous dispatch')
        print(json.dumps(dict(task=name, category=category, arm=arm, route=routes[0].decode(),
                              prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                              **result)), flush=True)


if __name__ == '__main__':
    main()
