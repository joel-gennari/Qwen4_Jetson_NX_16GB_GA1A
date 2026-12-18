"""Detached single-slot context screen on the verified owner. Synthetic inputs only."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import time

from ga1a_os import headless, terminal
if __package__:
    from ga1a_os import ista_session as peer
else:
    import peer


# Three large IQ3_S gate/up pairs. Leave all other tensors on the original path.
MAP = ('-ot', r'^blk[.](33|38|39)[.]ffn_(up|down|gate|gate_up)_exps[.]weight$=CPU')
OPTIONS = {
    'base': (),
    'mapped': MAP,
    'cold': ('--ctx-checkpoints', '0'),
    'mapped-cold': (*MAP, '--ctx-checkpoints', '0'),
}


def source(n, last):
    filler = ''.join(f'item_{i:05d} = {i%977:03d}\n' for i in range(n))
    return ('Read the configuration. Return the three codes for start, middle and end '
            'in that order, separated by spaces, with no other text.\n'
            'start = RED\n'+filler+'middle = JADE\n'+filler+f'end = {last}\n'
            'What are the start, middle and end codes? Reply with three words only.')


def count(model, text):
    body = dict(model='qwen4', messages=[dict(role='user', content=text)],
                chat_template_kwargs=dict(enable_thinking=True), qwen4_mode='coding')
    with model.http('/v1/chat/completions/input_tokens', body) as response:
        return json.load(response)['input_tokens']


def fit(model):
    target = model.context - 1024
    base = count(model, source(0, 'BLUE'))
    step = (count(model, source(40, 'BLUE')) - base)/40
    n = int((target - base - 12)/step)
    for _ in range(5):
        size = count(model, source(n, 'BLUE'))
        if target-48 <= size <= target-8:
            return n
        n += round((target-size-20)/step)
    raise ValueError('Unexpected tokenizer')


def ask(model, text, expect, private=None):
    body = terminal.request_body([], text, False, 'short')
    start = time.monotonic()
    answer = ''
    thought = done = False
    timings = finish = None
    for line in model.transport(None, '', body):
        if not line.startswith(b'data:'):
            continue
        if line[5:].strip() == b'[DONE]':
            done = True
            break
        event = json.loads(line[5:])
        timings = event.get('timings') or timings
        for choice in event.get('choices', []):
            delta = choice['delta']
            thought |= bool(delta.get('reasoning_content') or delta.get('reasoning'))
            answer += delta.get('content') or ''
            finish = choice.get('finish_reason') or finish
    if not timings or timings['cache_n'] or timings['prompt_n'] != count(model, text):
        raise ValueError('Unexpected prompt accounting')
    result = sha256(answer.strip().encode()).hexdigest()
    if private is not None:
        with private.open('x') as out:
            out.write(answer.strip())
    return dict(sha256=result, match=result==expect, thought=thought, complete=done and finish=='stop',
                seconds=round(time.monotonic()-start,2), prompt=timings['prompt_n'],
                generated=timings['predicted_n'], prefill_ms=timings['prompt_ms'])


def stats(work):
    with (work/'monitor.csv').open() as f:
        rows = list(csv.DictReader(f))
    return dict(min_mib=min(int(r['available_MiB']) for r in rows),
                max_c=max(float(r['max_C']) for r in rows), samples=len(rows))


def record(row):
    print(json.dumps(row,sort_keys=True),flush=True)


def dispatch(path):
    log = path.read_text(errors='replace')
    routes = re.findall(r'qwen4_route=(\w+)', log)
    counts = re.findall(r'ISTA130 totals (\d+) (\d+)', log)
    return dict(coding=routes.count('coding'), routes=len(routes),
                four_rows='GA1A_GROUP84 rows=4' in log,
                graph_hits=sum(int(a) for a,b in counts),
                cuda_mib=[float(n) for n in re.findall(r'CUDA0 model buffer size = +([0-9.]+) MiB', log)])


def trial(folder, profile, k, task, expected, location):
    work = folder/f'{profile}-{k}'
    work.mkdir()
    row = dict(k=k, profile=profile)
    flags = (*OPTIONS[profile], '-lv', '4')
    path = work/'server.log'
    try:
        with path.open('xb') as log, peer.running_ista(work, terminal, k*1024, flags, log=log) as model:
            record(dict(k=k,ready=True,**stats(work)))
            row['repair'] = ask(model, task, expected, location/f'{k}.private')
            record(dict(k=k,repair=row['repair'],**stats(work)))
            n = fit(model)
            for word in ('BLUE','GOLD'):
                text = source(n, word)
                row[word] = ask(model, text, sha256(('RED JADE '+word).encode()).hexdigest())
                record(dict(k=k,**{word:row[word]},**stats(work)))
        row.update(dispatch(path))
        row['capacity'] = capacity(row)
        row['passed'] = row['capacity'] and row['repair']['match']
    finally:
        row.update(stats(work))
        record(row)
    return row


def capacity(row):
    return (row['coding']==row['routes']==4 and row['four_rows'] and row['graph_hits']>0
            and all(row[x]['match'] for x in ('BLUE','GOLD'))
            and all(row[x]['complete'] and row[x]['thought']
                    for x in ('repair','BLUE','GOLD'))
            and all(8 <= (row['k']-1)*1024-row[x]['prompt'] <= 48 for x in ('BLUE','GOLD')))


def main():
    location = Path(sys.argv[1])
    task, expected = json.loads((location/'case.json').read_text())
    profile = sys.argv[2]
    sizes = list(map(int, sys.argv[3:]))
    if profile not in OPTIONS or not sizes or any(k not in (2,4,8,16,32) for k in sizes):
        raise ValueError('Unknown capacity screen')
    with peer.pause_owner(headless) as (folder, check_stopped):
        previous = None
        for k in sizes:
            if previous and previous['min_mib'] - 25*(k-previous['k']) < 1300:
                record(dict(deferred=k))
                break
            check_stopped()
            row = trial(folder, profile, k, task, expected, location)
            if not row['capacity'] or row['min_mib'] < 1300 or row['max_c'] >= 75:
                break
            previous = row
    record(dict(restored=True))


if __name__ == '__main__':
    main()
