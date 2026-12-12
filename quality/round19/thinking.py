"""Guarded Jetson collection of synthetic quality answers for subsequent local review."""
import hashlib
import json
from pathlib import Path
import signal
import time

from quality.effort.trial import payload, probe, read, request


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def deadline(*_):
    raise TimeoutError('Quality request deadline')


def collect(data, log):
    slots = read('slots')
    if len(slots) != 1 or slots[0]['is_processing'] is not False:
        raise RuntimeError('Slot busy')
    offset = log.stat().st_size
    start = time.monotonic()
    observed = False
    final = ''
    first = stop = timing = None
    with request('v1/chat/completions', data) as stream:
        for line in stream:
            if not line.startswith(b'data: '):
                continue
            if line.strip() == b'data: [DONE]':
                break
            event = json.loads(line[6:])
            if event.get('error'):
                raise RuntimeError('Model stream failed')
            timing = event.get('timings') or timing
            for choice in event.get('choices', []):
                delta = choice.get('delta', {})
                if delta.get('reasoning_content') or delta.get('reasoning'):
                    observed = True
                final += delta.get('content') or ''
                if first is None and final.strip():
                    first = round(time.monotonic()-start, 4)
                stop = choice.get('finish_reason') or stop
    elapsed = round(time.monotonic()-start, 4)
    with log.open('rb') as f:
        f.seek(offset)
        routes = [s.split(b'qwen4_route=')[1].split()[0] for s in f if b'qwen4_route=' in s]
    if not observed or routes != [b'edits'] or not timing or timing.get('cache_n') != 0 or stop not in ('length', 'stop'):
        raise RuntimeError('Check route, cache and completion')
    return final, dict(finish=stop, first_s=first, wall_s=elapsed, cached=0, route='edits',
                       observed=observed, answer_sha256=digest(final), tokens=timing['predicted_n'],
                       generation_ms=timing['predicted_ms'], prompt_tokens=timing['prompt_n'])


def short(text):
    return dict(payload(text, 'full'), presence_penalty=1.5, reasoning_budget_tokens=512,
                max_tokens=1536)


def main():
    out = Path(__file__).resolve().parents[2]
    log = Path(Path('logs/latest').read_text().strip())
    probe()
    signal.signal(signal.SIGALRM, deadline)
    with (out/'answers.private').open('x') as f:
        for line in (out/'requests.jsonl').read_text().splitlines():
            job = json.loads(line)
            text = job.pop('text')
            data = short(text)
            signal.alarm(90)
            try:
                answer, result = collect(data, log)
            finally:
                signal.alarm(0)
            print(json.dumps(answer), file=f, flush=True)
            print(json.dumps(dict(**job, prompt_sha256=digest(text), limit=1536, **result)), flush=True)


if __name__ == '__main__':
    main()
