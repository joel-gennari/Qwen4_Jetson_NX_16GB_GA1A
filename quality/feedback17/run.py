"""One guarded repair and at most one test-constrained revision, no hidden tests."""
import json
from pathlib import Path
import re
import signal
import time

from quality.arrays17.run import deadline, idle
from quality.effort.trial import payload, probe, request
from quality.feedback17.examples import EXAMPLES
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "repairs"))
from quality.repairs.run import measure
from quality.repairs.tasks import TASKS, prompt


def grammar(options):
    if not options:
        return 'root ::= [ABC] [ABC] [ABC]'
    if len(options) < 2 or any(not re.fullmatch('[ABC]{3}', code) for code in options):
        raise ValueError('Invalid public filter')
    return 'root ::= ' + ' | '.join(map(json.dumps, options))


def attempt(text, options, log):
    data = dict(payload(text, 'off'), presence_penalty=1.5, max_tokens=16,
                grammar=grammar(options))
    idle()
    offset = log.stat().st_size
    start = time.monotonic()
    with request('v1/chat/completions', data) as stream:
        timings = {}
        def checked_stream():
            for line in stream:
                if line.startswith(b'data: {'):
                    timings.update(json.loads(line[6:]).get('timings') or {})
                yield line
        result = measure(checked_stream(), start)
    if timings.get('cache_n') != 0:
        raise ValueError('Expected a fresh prompt')
    with log.open('rb') as f:
        f.seek(offset)
        routes = [s.split(b'qwen4_route=')[1].split()[0] for s in f if b'qwen4_route=' in s]
    if (len(routes) != 1 or routes[0] not in (b'coding', b'edits') or result['observed']
            or result['finish'] != 'stop' or not result['patch']
            or (options and result['patch'] not in options)):
        raise RuntimeError('Unexpected routing, reasoning, stop or patch')
    return dict(**result, cached=0, generation_ms=timings['predicted_ms'], route=routes[0].decode())


def solve(name, options, log):
    text = prompt(name)
    first = attempt(text, None, log)
    if first['patch'] in options:
        return [first]
    call, value = EXAMPLES[name]
    retry = (f"Your proposed patch {first['patch']} failed a test. "
             f"{call} must return {json.dumps(value)}. Reconsider each menu.\n" + text)
    return [first, attempt(retry, options, log)]


def main():
    options = json.loads(Path(__file__).with_name('allowed.json').read_text())
    log = Path(Path('logs/latest').read_text().strip())
    probe()
    signal.signal(signal.SIGALRM, deadline)
    for name in TASKS:
        signal.alarm(90)
        try:
            steps = solve(name, options[name], log)
        finally:
            signal.alarm(0)
        print(json.dumps(dict(task=name, steps=steps)), flush=True)


if __name__ == '__main__':
    main()
