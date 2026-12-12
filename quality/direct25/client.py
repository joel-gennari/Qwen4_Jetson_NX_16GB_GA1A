"""Read frozen synthetic requests on the isolated Jetson. Keep only final text private."""
import hashlib
import json
from pathlib import Path
import re
import signal
import sys
import time
import urllib.request

HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def request(path, data=None):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request('http://127.0.0.1:18094/' + path, body, {'Content-Type':'application/json'})
    return HTTP.open(req, timeout=240)


def read(path):
    with request(path) as response:
        return json.load(response)


def counters(log, offset, direct, timings):
    for _ in range(50):
        with log.open('rb') as f:
            f.seek(offset)
            lines = f.read()
        routes = re.findall(rb'qwen4_route=(\w+)', lines)
        counts = re.findall(rb'qwen4_depth=(-?\d+) rounds=(\d+) peak=(\d+) proposed=(\d+) accepted=(\d+)', lines)
        if routes and counts:
            break
        time.sleep(.02)
    route, = routes
    group, = counts
    cap, rounds, peak, total, accepted = map(int, group)
    if (cap, total, accepted) != (0 if direct else -1, timings.get('draft_n', 0), timings.get('draft_n_accepted', 0)):
        raise RuntimeError('Slot mismatch')
    if direct and any((rounds, peak, total, accepted)) or not direct and not total:
        raise RuntimeError('Proposal mismatch')
    return dict(route=route.decode(), rounds=rounds, peak=peak, proposed=total, accepted=accepted)


def collect(log, name, data, direct):
    slot, = read('slots')
    if slot['is_processing'] is not False or 'qwen4_depth' in data:
        raise RuntimeError('Unexpected slot or depth')
    offset = log.stat().st_size
    start = time.monotonic()
    observed = False
    answer = ''
    first = stop = timings = None
    with request('v1/chat/completions', dict(data, qwen4_depth=0) if direct else data) as stream:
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
    if observed != data['chat_template_kwargs']['enable_thinking'] or not timings or timings['cache_n'] or stop not in ('stop','length'):
        raise RuntimeError('Check thinking, cache and stop')
    return answer, dict(name=name, direct=direct, budget=data.get('reasoning_budget_tokens', 0),
                        observed=observed, first_s=first, wall_s=elapsed, finish=stop, cached=0,
                        prompt_sha256=digest(data['messages'][0]['content']), answer_sha256=digest(answer),
                        prompt_tokens=timings['prompt_n'], tokens=timings['predicted_n'],
                        generation_ms=timings['predicted_ms'], **counters(log, offset, direct, timings))


def deadline(*_):
    raise TimeoutError('Deadline reached')


def main(log, pid):
    signal.signal(signal.SIGALRM, deadline)
    identity = Path(f'/proc/{pid}/stat')
    since = identity.read_text().split()[21]
    props = read('props')
    if props.get('qwen4_depth_max') != 4 or props['default_generation_settings']['n_ctx'] != 32768:
        raise RuntimeError('Check context and library')
    jobs = json.loads(Path(__file__).with_name('requests.json').read_text())
    with (log.parent/'answers.private').open('x') as answers:
        for i, (name, data) in enumerate(jobs):
            for direct in ((True,False) if i%2 else (False,True)):
                signal.alarm(240)
                answer, row = collect(log, name, data, direct)
                signal.alarm(0)
                if identity.read_text().split()[21] != since:
                    raise RuntimeError('Process changed')
                print(json.dumps(answer), file=answers, flush=True)
                print(json.dumps(row), flush=True)
    if read('health')['status'] != 'ok':
        raise RuntimeError('Server unhealthy')


if __name__ == '__main__':
    main(Path(sys.argv[2]), int(sys.argv[3]))
