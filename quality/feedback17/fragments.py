"""Ask for the actual replacements. Map only exact choices back to original IDs."""
import json
from pathlib import Path
import signal
import time

from quality.feedback17.rotate import rotated, SLOT
from quality.feedback17.run import TASKS, deadline, idle, payload, probe, request

OLD = 'Reply only with three uppercase letters, no spaces or explanation.'
NEW = ('Copy the exact replacement text for each menu. Give the three replacements '
       'in source order, one per line, without labels or explanation.')


def choices(name, allowed):
    menus = [s.split('§') for s in SLOT.findall(TASKS[name])]
    mapping = {'\n'.join(menu['ABC'.index(c)] for menu, c in zip(menus, code, strict=True)): code
               for code in allowed}
    if len(mapping) != len(allowed) or any(s.count('\n') != 2 for s in mapping):
        raise ValueError('Ambiguous alternatives')
    return mapping


def query(name, shift, options):
    original = rotated(name, shift)
    if not original.endswith(OLD):
        raise ValueError('Unexpected question format')
    data = dict(payload(original.removesuffix(OLD) + NEW, 'off'),
                presence_penalty=1.5, max_tokens=128,
                grammar='root ::= ' + ' | '.join(map(json.dumps, sorted(options))))
    return data


def attempt(data, options, log):
    idle()
    offset = log.stat().st_size
    start = time.monotonic()
    final = ''
    stop = timing = None
    with request('v1/chat/completions', data) as stream:
        for line in stream:
            if not line.startswith(b'data: '):
                continue
            if line.strip() == b'data: [DONE]':
                break
            event = json.loads(line[6:])
            if event.get('error'):
                raise RuntimeError('Model stream error')
            timing = event.get('timings') or timing
            for choice in event.get('choices', []):
                delta = choice.get('delta', {})
                if delta.get('reasoning_content') or delta.get('reasoning'):
                    raise RuntimeError('Unexpected reasoning')
                final += delta.get('content') or ''
                stop = choice.get('finish_reason') or stop
    wall = round(time.monotonic()-start, 4)
    with log.open('rb') as f:
        f.seek(offset)
        routes = [s.split(b'qwen4_route=')[1].split()[0] for s in f if b'qwen4_route=' in s]
    if len(routes) != 1 or routes[0] not in (b'coding', b'edits') or timing.get('cache_n') != 0:
        raise ValueError('Unexpected dispatch')
    if stop not in ('stop','length'):
        raise ValueError('Unexpected stop')
    return dict(patch=options.get(final) if stop == 'stop' else None, finish=stop,
                route=routes[0].decode(), wall_s=wall, generated=timing['predicted_n'],
                cached=0, generation_ms=timing['predicted_ms'])


def main():
    allowed = json.loads(Path(__file__).with_name('allowed.json').read_text())
    log = Path(Path('logs/latest').read_text().strip())
    probe()
    signal.signal(signal.SIGALRM, deadline)
    for i, name in enumerate(TASKS):
        options = choices(name, allowed[name])
        for j in range(3):
            shift = (i+j) % 3
            signal.alarm(90)
            try:
                step = attempt(query(name, shift, options), options, log)
            finally:
                signal.alarm(0)
            print(json.dumps(dict(task=name, shift=shift, step=step)), flush=True)


if __name__ == '__main__':
    main()
