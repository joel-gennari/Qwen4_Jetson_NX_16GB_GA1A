"""Measure an isolated boost72 server. Only emit synthetic case counters and hashes."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
GPU = Path('/sys/class/devfreq/17000000.gpu')


def prefixes(text, timings):
    entries = []
    replay = None
    pattern = rb'accepted +(\d+)/ *(\d+) draft tokens( \(restore checkpoint\))?'
    for accepted, proposed, restore in re.findall(pattern, text):
        a, n = int(accepted), int(proposed)
        if replay is not None:
            # Re-evaluation of the accepted prefix plus one correction is not a proposal.
            if restore or a != replay or n != replay:
                raise ValueError('Inconsistent checkpoint replay')
            replay = None
            continue
        entries.append((a, n))
        if restore:
            replay = a + 1
    if (not entries or replay is not None or any(a > n or not n for a, n in entries)
            or sum(n for a, n in entries) != timings['draft_n']
            or sum(a for a, n in entries) != timings['draft_n_accepted']):
        raise ValueError('Inconsistent draft log')
    return dict(rounds=len(entries), proposed=[sum(n >= i for a, n in entries) for i in range(1, 5)],
                accepted=[sum(a >= i for a, n in entries) for i in range(1, 5)],
                longer_than_four=sum(n > 4 for a, n in entries))


def counters(pid):
    fields = (Path('/proc') / pid / 'stat').read_text().split()
    return int(fields[9]), int(fields[11]), int((GPU/'cur_freq').read_text())


def context(log):
    from long_client import FOLLOW, Trial, require, turn
    trial = Trial(log.parent)
    trial.log = log
    for size in (20000, 28000):
        prefix, ids = trial.fit(size)
        follow = prefix + [turn('assistant', '7'), turn('user', FOLLOW)]
        continuation = trial.tokens(follow, 48)
        require(continuation[:size] == ids and size < len(continuation) < 32768-48,
                'changed prefix or insufficient headroom')
        run = dict(size=size)
        trial.complete(run, 'prefix', prefix, size)
        trial.complete(run, 'return', follow, len(continuation), reuse=size)
        with (log.parent/'context.jsonl').open('a') as out:
            print(json.dumps(run), file=out)


def measure(log, mode):
    from bench import generate
    pid = subprocess.check_output(['pgrep', '-x', 'llama-server'], text=True).strip()
    generate(18094, ('warm', 'Write a Python function to triple each integer in a list.', 24, None), 0)
    if mode in ('control', 'profile'):
        # Begin the matched request before the delayed Nsight capture starts.
        time.sleep(max(0, begin + 34 - time.monotonic()))
    jobs = json.loads((HERE/'tasks.json').read_text())
    if mode == 'context':
        context(log)
        jobs = []
    elif mode != 'positions':
        jobs = jobs[:1]
    for job in jobs:
        offset = log.stat().st_size
        before = counters(pid)
        row = generate(18094, job['task'], 0)
        after = counters(pid)
        with log.open('rb') as f:
            f.seek(offset)
            text = f.read()
        routes = re.findall(rb'qwen4_route=(\w+)', text)
        t = row['timings']
        digest = sha256(row.pop('answer').encode()).hexdigest()
        expected = job['expected']
        if (routes != [expected['route'].encode()] or t['cache_n'] or digest != expected['sha256']
                or row['finish'] != expected['finish'] or any(t[k] != expected[k] for k in
                ('prompt_n', 'predicted_n', 'draft_n', 'draft_n_accepted'))):
            raise ValueError('Replay mismatch ' + row['case'])
        record = dict(case=row['case'], sha256=digest, first_s=row['first_s'], wall_s=row['total_s'],
                      route=expected['route'], minor_faults=after[0]-before[0], major_faults=after[1]-before[1],
                      gpu_hz=[before[2], after[2]], **{k:t[k] for k in ('prompt_n','prompt_ms','predicted_n',
                      'predicted_ms','draft_n','draft_n_accepted')})
        if mode == 'positions':
            record['prefix'] = prefixes(text, t)
        with (log.parent/f'{mode}.jsonl').open('a') as out:
            print(json.dumps(record), file=out)
    seen = set(re.findall(rb'GA1A_DOWN72 ([a-z]+) mode=([0-9]+)', log.read_bytes()))
    if seen != {(b'xs', b'4'), (b'xxs', b'5'), (b's', b'4')}:
        raise ValueError('Check dispatch')
    print(mode, 'dispatch verified', flush=True)


if __name__ == '__main__':
    import compare
    begin = time.monotonic()
    out, mode = sys.argv[1:]
    if mode not in ('control', 'profile', 'positions', 'context'):
        raise ValueError('Unknown measurement')
    os.environ['LLAMA_TRACE'] = '1' if mode == 'positions' else '0'
    compare.trial(Path(out).resolve(), 0, schedule=[('B',mode)],
                  libraries={'B':'down72/full'}, measure=measure, depth=4,
                  template=compare.ROOT/'contracts16/contract.jinja')
