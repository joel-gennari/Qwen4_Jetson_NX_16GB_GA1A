"""One warmed private process. Compare fixed prompt limits and the adaptive request."""
import json
from pathlib import Path
import re
import signal
import sys
from urllib.error import HTTPError

if __package__:
    from quality.direct25 import client
else:
    import client

HISTORY = ('delay_refund', 'spare_keys_shelf')
FIXED = ((None, False), (128, False), (128, True), (None, True))


def schedule(jobs):
    historical = tuple(name for name, _ in jobs) == HISTORY
    modes = FIXED if historical else FIXED + (('auto', False), ('auto', True))
    for i, (name, data) in enumerate(jobs):
        for width, direct in reversed(modes) if i % 2 else modes:
            yield name, data, width, direct


def check(row):
    width, n = row['request'], row['prompt_tokens']
    limit = 128 if width == 'auto' and 128 < n <= 512 else 1024 if width in ('auto', None) else width
    if (row['batch'] != limit or row['processed'] != n or not 0 < row['largest'] <= min(limit, n)
            or not 1 <= row['chunks'] <= n or row['chunks'] * row['largest'] < n
            or row['route'] != 'edits' or row['cached'] or row['observed'] != bool(row['budget'])
            or not 0 <= row['accepted'] <= row['proposed'] or row['prompt_ms'] <= 0):
        raise ValueError('Invalid prefill dispatch or route')
    if row['direct']:
        if any(row[k] for k in ('proposed', 'rounds', 'peak')):
            raise ValueError('Unexpected Direct proposals')
    elif min(row[k] for k in ('proposed', 'rounds', 'peak')) <= 0:
        raise ValueError('Missing ordinary proposals')


def main(log, pid):
    signal.signal(signal.SIGALRM, client.deadline)
    proc = Path(f'/proc/{pid}')
    since = (proc/'stat').read_text().split()[21]
    cmd = (proc/'cmdline').read_bytes().decode().split('\0')
    props = client.read('props')
    if (props['default_generation_settings']['n_ctx'] != 32768 or props.get('qwen4_depth_max') != 4
            or props.get('qwen4_prompt_batch_max') != 1024 or props.get('qwen4_prompt_batch_auto_max') != 512
            or any(cmd[-cmd[::-1].index(flag)] != value for flag, value in
                   [('-b', '1024'), ('-ub', '1024'), ('--spec-draft-n-max', '4')])):
        raise RuntimeError('Check startup options')
    jobs = json.loads(Path(__file__).with_name('requests.json').read_text())
    for invalid in (True, 128.0, 0, 127, '128', 'AUTO', None):
        try:
            with client.request('v1/chat/completions', dict(jobs[0][1], qwen4_prompt_batch=invalid)):
                raise RuntimeError('Invalid batch accepted')
        except HTTPError as exc:
            if exc.code != 400 or b'qwen4_prompt_batch' not in exc.read():
                raise
    with (log.parent/'answers.private').open('x') as answers:
        for name, data, width, direct in schedule(jobs):
            signal.alarm(240)
            offset = log.stat().st_size
            request = data if width is None else dict(data, qwen4_prompt_batch=width)
            answer, row = client.collect(log, name, request, direct)
            with log.open('rb') as stream:
                stream.seek(offset)
                group, = re.findall(rb'qwen4_prompt_batch=(\d+) chunks=(\d+) peak=(\d+) processed=(\d+)', stream.read())
            batch, chunks, peak, processed = map(int, group)
            if (batch, chunks, peak) != (row['batch'], row['chunks'], row['largest']):
                raise RuntimeError('Final timings disagree with slot')
            row.update(request=width, processed=processed)
            check(row)
            if (proc/'stat').read_text().split()[21] != since or '</think>' in answer or '<think>' in answer:
                raise RuntimeError('Unexpected process or delimiters')
            signal.alarm(0)
            print(json.dumps(answer), file=answers, flush=True)
            print(json.dumps(row), flush=True)
    if client.read('health')['status'] != 'ok':
        raise RuntimeError('Server unhealthy')


if __name__ == '__main__':
    main(Path(sys.argv[1]), int(sys.argv[2]))
