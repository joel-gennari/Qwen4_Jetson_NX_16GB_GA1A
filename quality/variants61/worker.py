"""Isolated quantisation comparison. The monitor owns this process and every server."""
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

import client
import manager
from manager import BUNDLE, require
import worker52
import response_format

WINDOW = 8192
QUANTS = ('IQ1_M', 'IQ2_XXS')
SMOKE = dict(id='health', example=False, prompt='What is 3 plus 4? Reply with the digit only.')


def idle():
    with client.request('slots') as response:
        slot, = json.load(response)
    require(slot['is_processing'] is False and slot['n_ctx'] == WINDOW, 'Unexpected slot')


def shape(text):
    if not text:
        return 'empty'
    if re.fullmatch('[A-D]', text):
        return 'letter'
    if re.fullmatch(r'[^a-zA-Z0-9]*[A-D][^a-zA-Z0-9]*', text):
        return 'decorated letter'
    if re.match(r'[A-D]\b', text):
        return 'letter with additional text'
    if re.search(r'\b[A-D]\b', text):
        return 'other text containing a letter choice'
    return 'other text'


def generate(job, log, boost, *, thinking=True, limit=3072):
    idle()
    offset = log.stat().st_size
    body = dict(model='qwen4', messages=[client.turn('user', job['prompt'])],
                seed=1, temperature=0, presence_penalty=1.5, stream=True, cache_prompt=False,
                max_tokens=limit, chat_template_kwargs={'enable_thinking': thinking})
    if thinking:
        body['reasoning_budget_tokens'] = 512
    if boost:
        body['qwen4_mode'] = 'coding'
    path = 'v1/chat/completions'
    with client.request(path+'/input_tokens', dict(body, stream=False)) as response:
        total = json.load(response)['input_tokens']
    require(0 < total <= WINDOW - body['max_tokens'], 'Oversized input')
    start = time.monotonic()
    answer = ''
    timings = stop = None
    ended = thought = False
    with client.request(path, body) as stream:
        for line in stream:
            if not line.startswith(b'data: '):
                continue
            if line.strip() == b'data: [DONE]':
                ended = True
                break
            event = json.loads(line[6:])
            require(not event.get('error'), 'Generation error')
            timings = event.get('timings') or timings
            for choice in event.get('choices', []):
                delta = choice.get('delta', {})
                thought |= bool(delta.get('reasoning_content') or delta.get('reasoning'))
                answer += delta.get('content') or ''
                stop = choice.get('finish_reason') or stop
    elapsed = time.monotonic()-start
    require(ended and stop and timings, 'Incomplete completion')
    require(timings['prompt_n'] == total and timings['cache_n'] == 0, 'Unexpected reuse or count')
    if boost:
        routes = re.findall(rb'qwen4_route=(\w+)', client.changes(log, offset))
        require(routes == [b'coding'], 'Routing mismatch')
    return dict(id=job['id'], finish=stop, thought=thought, input=total,
                seconds=round(elapsed, 4), generated=timings['predicted_n'],
                generation_ms=timings['predicted_ms'], proposed=timings.get('draft_n', 0),
                accepted=timings.get('draft_n_accepted', 0)), answer


def call(job, log, boost, diagnostic=False):
    row, answer = generate(job, log, boost)
    verdict = answer.strip()
    if job == SMOKE:
        require(verdict == '7' and row['finish'] == 'stop', 'Failed startup answer')
    if diagnostic:
        return dict({k: row[k] for k in ('id', 'generated', 'finish', 'thought', 'input')},
                    shape=shape(verdict))
    return dict(row, example=job['example'], normalized=response_format.choice(verdict),
                choice=verdict if verdict in ('A', 'B', 'C', 'D') else None)


def run(quant, boost, jobs, diagnostic=False, *, tag=None, measure=call, launch=worker52.launch,
        check_loaded=manager.loaded):
    tag = tag or quant + ('-boost' if boost else '-stock')
    require(not manager.processes() and not manager.cancelled, 'Server active or trial cancelled')
    manager.quiet()
    begin = client.telemetry(BUNDLE)['samples']
    args, env = launch() if boost else (
        ['./serve', quant, '0', str(WINDOW), '18094', '--temp', '0'], dict(os.environ))
    args[1], args[3] = quant, str(WINDOW)
    log = BUNDLE/(tag+'.log')
    print('Starting', tag, flush=True)
    with log.open('x') as out:
        proc = subprocess.Popen(args, env=env, stdout=out, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL)
        try:
            for _ in range(240):
                require(proc.poll() is None and not manager.cancelled, 'Startup failed')
                try:
                    with client.request('health') as response:
                        if json.load(response)['status'] == 'ok':
                            break
                except OSError:
                    pass
                time.sleep(1)
            else:
                raise TimeoutError('Server startup')
            require(manager.processes() == [proc.pid], 'Unexpected inference process')
            maps = Path(f'/proc/{proc.pid}/maps').read_text()
            require(f'UD-{quant}-00001' in maps or any(
                'loading model' in line and f'UD-{quant}-00001' in line
                for line in log.read_text(errors='replace').splitlines()), 'Wrong target')
            if boost:
                check_loaded(proc.pid)
            else:
                require('libggml-cuda.so' in maps and 'dot-experiment' not in maps and
                        '/router/' not in maps and '/coding-build/' not in maps, 'Stock mappings')
            call(SMOKE, log, boost)
            print('Startup passed', tag, flush=True)
            with (BUNDLE/(tag+'.jsonl')).open('x') as report:
                for job in jobs:
                    require(not manager.cancelled and proc.poll() is None, 'Stopped')
                    row = measure(job, log, boost, diagnostic)
                    print(json.dumps(row), file=report, flush=True)
            idle()
            if boost:
                check_loaded(proc.pid)
            time.sleep(1)
            stats = client.telemetry(BUNDLE, begin)
            print('Complete', tag, stats, flush=True)
        finally:
            worker52.stop(proc)
    return stats


def guard():
    parent = Path(f'/proc/{os.getppid()}/cmdline').read_bytes().split(b'\0')
    require(parent[1:4] == [b'-B', b'tune/monitor.py', os.fsencode(BUNDLE/'guard.csv')],
            'Requires the one-second guard')
    signal.signal(signal.SIGTERM, manager.cancel)
    signal.signal(signal.SIGINT, manager.cancel)


def main():
    guard()
    if (BUNDLE/'format.json').is_file():
        sample = json.loads((BUNDLE/'format.json').read_text())
        require(len(sample) == 4 and not (BUNDLE/'jobs.json').exists(), 'Expected separate replay')
        run('IQ1_M', True, sample, diagnostic=True)
        return
    jobs = json.loads((BUNDLE/'jobs.json').read_text())
    require(len(jobs) == 24, 'Expected 12 paired requests per quant')
    stats = {}
    for quant in QUANTS:
        stats[quant+'-stock'] = run(quant, False, [])
    for quant in QUANTS:
        stats[quant] = run(quant, True, jobs)
    (BUNDLE/'stats.json').write_text(json.dumps(stats))


if __name__ == '__main__':
    main()
