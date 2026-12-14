"""Isolated, synthetic 32K slot trial. Only the guard wrapper may launch this client."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
from statistics import median
import sys
import time
import urllib.request


SIZES = (1024, 25000)
SIDE = 800
EXPECTED = [174, 826, 593]
FOLLOW = ('What are the integer codes for Alder, Birch and Cedar, in that order? '
          'Return only a JSON array of three integers. No explanation or Markdown.')
BASE = 'http://127.0.0.1:18094/'
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Rejected(Exception):
    """Messages here are fixed client labels, never model text or raw responses."""


def require(condition, message):
    if not condition:
        raise Rejected(message)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def request(path, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(BASE + path, body, {'Content-Type': 'application/json'})
    return HTTP.open(req, timeout=300)


def turn(role, content):
    return dict(role=role, content=content)


def conversation(pad, side=False):
    if side:
        text = ('A delivery has two cartons with two apples each. Ignore the padding.\n'
                'Padding:' + ' z' * pad + '\nHow many apples? Reply with a single digit.')
    else:
        text = ('Remember the three locker codes. Ignore both padding lines.\n'
                'Alder code = 174\nPadding:' + ' x' * (pad // 2)
                + '\nBirch code = 826\nPadding:' + ' y' * (pad - pad // 2)
                + '\nCedar code = 593\nAcknowledge with the single digit 7 only.')
    return [turn('user', text)]


def payload(messages, limit, reuse):
    data = dict(model='qwen4', messages=messages, max_tokens=limit, temperature=0,
                seed=1, stream=True, id_slot=0, qwen4_mode='coding', cache_prompt=reuse,
                chat_template_kwargs={'enable_thinking': False})
    if limit == 1:
        data['grammar'] = 'root ::= [0-9]'
    return data


def slot_counts(row, prompt, cache):
    require(row['fresh'] + row['reused'] == prompt, 'rendered prompt length mismatch')
    require(row['reused'] == cache, 'unexpected cache reuse')


def stream_result(stream, start):
    answer = ''
    first = stop = timings = None
    ended = False
    for line in stream:
        if not line.startswith(b'data: '):
            continue
        if line.strip() == b'data: [DONE]':
            ended = True
            break
        event = json.loads(line[6:])
        require(not event.get('error'), 'stream error')
        timings = event.get('timings') or timings
        for choice in event.get('choices', []):
            delta = choice.get('delta', {})
            require(not delta.get('reasoning') and not delta.get('reasoning_content'), 'thinking on')
            answer += delta.get('content') or ''
            if first is None and answer.strip():
                first = time.monotonic() - start
            stop = choice.get('finish_reason') or stop
    require(ended and first is not None and timings and stop, 'incomplete completion')
    row = dict(answer_sha256=digest(answer), finish=stop, first_s=first,
               wall_s=time.monotonic()-start, fresh=timings['prompt_n'], reused=timings['cache_n'],
               generated=timings['predicted_n'], proposed=timings.get('draft_n', 0),
               accepted=timings.get('draft_n_accepted', 0),
               prompt_s=timings['prompt_ms']/1000, generation_s=timings['predicted_ms']/1000)
    for key in ('fresh', 'reused', 'generated', 'proposed', 'accepted'):
        require(type(row[key]) is int and row[key] >= 0, 'invalid token counts')
    require(row['fresh'] and row['generated'] and row['accepted'] <= row['proposed'],
            'inconsistent token counts')
    for key in ('first_s', 'wall_s', 'prompt_s', 'generation_s'):
        require(math.isfinite(row[key]) and row[key] >= 0, 'invalid timing')
    return row, answer


def telemetry(root, start=0):
    path = root/'guard.csv'
    require(time.time() - path.stat().st_mtime < 5, 'stale telemetry')
    with path.open() as stream:
        samples = list(csv.DictReader(stream))
    require(samples, 'missing telemetry')
    # Include the last sample before a run for very short operations.
    rows = samples[max(0, start-1):]
    temps = [float(row['max_C']) for row in rows]
    ram = [int(row['available_MiB']) for row in rows]
    require(rows and all(0 < t < 75 for t in temps) and min(ram) >= 1200, 'guard limit')
    return dict(samples=len(rows), peak_C=max(temps), min_MiB=min(ram))


def changes(log, offset):
    with log.open('rb') as source:
        source.seek(offset)
        text = source.read()
    require(not re.search(rb'(?:draft state|checkpoint|indexer|recurrent)[^\n]*(?:dropped|ignored|mismatch)'
                          rb'|failed to load context checkpoint|invalid slot save file', text, re.I),
            'state restoration warning')
    return text


class Trial:
    def __init__(self, root, transport=request):
        self.root = root
        self.slots = root/'slots'
        self.log = root/'server.log'
        self.open = transport
        self.report = dict(ok=False, smoke_passed=False, eligible=False, runs=[],
                           cache='OS page cache retained', durability='No fsync or forced eviction',
                           phase='preflight', route='coding', seed=1, temperature=0,
                           thinking=False, prefix_limit=1, side_limit=1, return_limit=48)

    def read(self, path, data=None):
        with self.open(path, data) as stream:
            result = json.load(stream)
        require(not isinstance(result, dict) or 'error' not in result, 'server error')
        return result

    def idle(self, count=None):
        slot, = self.read('slots')
        require(slot['id'] == 0 and slot['n_ctx'] == 32768 and slot['is_processing'] is False
                and slot['speculative'] is True, 'slot unavailable or wrong configuration')
        if count is not None:
            require(slot.get('n_prompt_tokens') == count, 'slot length mismatch')

    def tokens(self, messages, limit=1):
        prompt = self.read('apply-template', payload(messages, limit, False))['prompt']
        require('Reasoning effort is set to off.' in prompt, 'unexpected template')
        ids = self.read('tokenize', dict(content=prompt, add_special=True, parse_special=True))['tokens']
        require(ids and all(type(token) is int and token >= 0 for token in ids), 'invalid token IDs')
        return ids

    def fit(self, size, side=False):
        pad = 0
        for _ in range(6):
            messages = conversation(pad, side)
            ids = self.tokens(messages)
            if len(ids) == size:
                return messages, ids
            pad += size - len(ids)
            require(0 <= pad <= size, 'padding out of range')
        raise Rejected('cannot fit exact prompt')

    def complete(self, run, label, messages, total, reuse=0, detour_start=None):
        self.report['phase'] = label
        self.idle()
        offset = self.log.stat().st_size
        limit = 48 if label == 'return' else 1
        data = payload(messages, limit, bool(reuse))
        start = time.monotonic()
        with self.open('v1/chat/completions', data) as stream:
            row, answer = stream_result(stream, start)
        run[label] = row
        if detour_start is not None:
            run['first_after_detour_s'] = start - detour_start + row['first_s']
            run['detour_s'] = start - detour_start + row['wall_s']
        slot_counts(row, total, reuse)
        self.idle(total if limit == 1 else None)
        routes = re.findall(rb'qwen4_route=(\w+)', changes(self.log, offset))
        require(routes == [b'coding'], 'route mismatch')
        if limit == 1:
            # The one sampled token is not decoded back into the slot.
            require(row['generated'] == 1 and row['finish'] == 'length', 'wrong priming budget')
            require(answer == ('7' if label == 'prefix' else '4'), 'wrong priming or side answer')
        else:
            require(row['finish'] == 'stop' and row['generated'] <= limit, 'continuation cutoff')
            require(0 < row['accepted'] <= row['proposed'], 'no accepted draft on continuation')
            try:
                values = json.loads(answer)
            except ValueError:
                raise Rejected('continuation format') from None
            require(values == EXPECTED and all(type(v) is int for v in values),
                    'wrong facts or side-task leakage')
        row['correct'] = True
        return row

    def snapshot(self, run, action, path, size):
        self.report['phase'] = action
        save = action == 'save'
        self.idle(size if save else SIDE)
        offset = self.log.stat().st_size
        start = time.monotonic()
        reply = self.read('slots/0?action='+action, dict(filename=path.name))
        elapsed = time.monotonic()-start
        count = reply['n_saved' if save else 'n_restored']
        nbytes = reply['n_written' if save else 'n_read']
        server_s = reply['timings'][action+'_ms']/1000
        require(reply['id_slot'] == 0 and reply['filename'] == path.name, 'wrong snapshot identity')
        require(type(nbytes) is int and type(count) is int and math.isfinite(server_s)
                and server_s >= 0, 'invalid snapshot telemetry')
        row = run[action] = dict(wall_s=elapsed, server_s=server_s, bytes=nbytes, tokens=count)
        file = path.lstat()
        require(stat.S_ISREG(file.st_mode) and file.st_uid == os.getuid() and
                file.st_nlink == 1 and file.st_size == nbytes and nbytes > 0, 'snapshot size or type')
        require(count == size, 'snapshot token count')
        self.idle(size)
        logs = changes(self.log, offset)
        verb = b'appended' if save else b'restored'
        require(logs.count(verb + b' the draft state') == 1, 'missing draft state')
        matches = re.findall(verb + rb' (\d+) context checkpoint\(s\)', logs)
        require(len(matches) == 1 and int(matches[0]) > 0, 'missing or ambiguous checkpoints')
        row['checkpoints'] = int(matches[0])
        row['draft'] = True
        if not save:
            require(all(row[k] == run['save'][k] for k in ('bytes', 'checkpoints')),
                    'partial slot restore')

    def phase(self, size, pairs):
        self.report['phase'] = 'render'
        prefix, ids = self.fit(size)
        side, side_ids = self.fit(SIDE, True)
        follow = prefix + [turn('assistant', '7'), turn('user', FOLLOW)]
        continuation = self.tokens(follow, 48)
        require(continuation[:size] == ids and size < len(continuation) < 32768-48,
                'continuation does not preserve the exact prefix')
        fixture = dict(prefix=size, side=SIDE, continuation=len(continuation),
                       token_hashes=[digest(json.dumps(x)) for x in (ids, side_ids, continuation)])
        self.report.setdefault('fixtures', []).append(fixture)
        order = [(0, 'warm')]
        for pair in range(1, pairs+1):
            arms = ('cold', 'snapshot') if pair % 2 else ('snapshot', 'cold')
            order.extend((pair, arm) for arm in arms)
        for pair, arm in order:
            run = dict(size=size, pair=pair, arm=arm)
            self.report['runs'].append(run)
            start_sample = telemetry(self.root)['samples']
            self.complete(run, 'prefix', prefix, size)
            path = self.slots/('smoke.bin' if size == SIZES[0] else f'pair{pair}.bin')
            require(not os.path.lexists(path), 'existing snapshot')
            snapshot = arm == 'snapshot'
            try:
                start = time.monotonic()
                if snapshot:
                    self.snapshot(run, 'save', path, size)
                if arm != 'warm':
                    self.complete(run, 'side', side, SIDE)
                if snapshot:
                    self.snapshot(run, 'restore', path, size)
                    run['combined_s'] = run['save']['wall_s'] + run['restore']['wall_s']
                    run['server_combined_s'] = run['save']['server_s'] + run['restore']['server_s']
                result = self.complete(run, 'return', follow, len(continuation),
                                       size if arm != 'cold' else 0, detour_start=start)
                if arm != 'warm':
                    run['check_overhead_s'] = (run['detour_s'] - run.get('combined_s', 0)
                                               - run['side']['wall_s'] - result['wall_s'])
                if arm == 'warm':
                    expected = result['answer_sha256']
                require(result['answer_sha256'] == expected, 'warm answer mismatch')
                run['guard'] = telemetry(self.root, start_sample)
            finally:
                if snapshot and os.path.lexists(path):
                    require(stat.S_ISREG(path.lstat().st_mode), 'unexpected snapshot type')
                    path.unlink()

    def run(self, smoke_only=False):
        directory = self.slots.lstat()
        require(stat.S_ISDIR(directory.st_mode) and not directory.st_mode & 0o077
                and directory.st_uid == os.getuid() and not any(self.slots.iterdir()),
                'expected empty private slots directory')
        require(self.read('health')['status'] == 'ok', 'health')
        self.idle()
        telemetry(self.root)
        self.phase(SIZES[0], 1)
        self.report['smoke_passed'] = True
        if not smoke_only:
            self.phase(SIZES[1], 3)
            self.report.update(summary(self.report['runs']))
        self.idle()
        self.report.update(ok=True, phase='complete', guard=telemetry(self.root))
        return self.report


def summary(rows):
    result = {}
    for arm in ('cold', 'snapshot'):
        runs = [r for r in rows if r['size'] == SIZES[1] and r['arm'] == arm]
        require([r['pair'] for r in runs] == [1, 2, 3], 'incomplete pairs')
        times = dict(check_overhead_s=[r['check_overhead_s'] for r in runs],
                     detour_s=[r['detour_s'] for r in runs],
                     first_after_detour_s=[r['first_after_detour_s'] for r in runs],
                     peak_C=[r['guard']['peak_C'] for r in runs],
                     min_MiB=[r['guard']['min_MiB'] for r in runs])
        for key in ('first_s', 'wall_s', 'prompt_s', 'reused', 'fresh'):
            times[key] = [r['return'][key] for r in runs]
        if arm == 'snapshot':
            for op in ('save', 'restore'):
                for key in ('wall_s', 'server_s'):
                    times[op + '_' + key] = [r[op][key] for r in runs]
            times['bytes'] = [r['save']['bytes'] for r in runs]
            times['combined_s'] = [r['combined_s'] for r in runs]
            times['server_combined_s'] = [r['server_combined_s'] for r in runs]
        result[arm] = {k: median(v) for k, v in times.items()}
    eligible = (result['snapshot']['combined_s'] < 5
                and result['snapshot']['detour_s'] < result['cold']['detour_s'])
    detours = {(r['pair'], r['arm']): r['detour_s'] for r in rows
               if r['size'] == SIZES[1] and r['pair']}
    return dict(medians=result, eligible=eligible,
                paired_savings_s=[detours[i, 'cold']-detours[i, 'snapshot'] for i in (1, 2, 3)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args()
    trial = Trial(args.root)
    try:
        parent = Path(f'/proc/{os.getppid()}/cmdline').read_bytes().split(b'\0')
        require(parent[1:3] == [b'-B', os.fsencode(args.root/'worker.py')], 'use monitored wrapper')
        trial.run(args.smoke)
    except Exception as error:
        trial.report.update(ok=False, eligible=False,
                            error=str(error) if isinstance(error, Rejected) else type(error).__name__)
        print(json.dumps(trial.report, allow_nan=False), flush=True)
        return 1
    print(json.dumps(trial.report, allow_nan=False), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
