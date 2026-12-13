"""Check explicit batch limits and cache boundaries outside the scored calls."""
import json
from pathlib import Path
import signal

if __package__:
    from quality.direct25 import client
else:
    import client


def probes(jobs):
    short = jobs[0][1]
    extended = jobs[2][1]
    for body, width in [(extended, 1024), (extended, 1024), (extended, 128),
                        (extended, 256), (extended, 512), (short, 'auto'), (short, 'auto')]:
        data = dict(body, stream=False, max_tokens=3, cache_prompt=True, qwen4_prompt_batch=width)
        with client.request('v1/chat/completions', data) as reply:
            stats = json.load(reply)['timings']
        yield dict(request=width, processed=stats['prompt_n'], cached=stats['cache_n'],
                   batch=stats['qwen4_prompt_batch'], largest=stats['qwen4_prompt_peak'],
                   chunks=stats['qwen4_prompt_chunks'])


def verify(rows):
    if [r['request'] for r in rows] != [1024, 1024, 128, 256, 512, 'auto', 'auto']:
        raise ValueError('Changed cache probes')
    for row in rows:
        width = row['request']
        if (row['batch'] != (128 if width == 'auto' else width)
                or not 0 < row['largest'] <= min(row['batch'], row['processed'])
                or not 0 < row['processed'] <= row['largest'] * row['chunks']
                or (width != 1024 and row['cached'] != 0)):
            raise ValueError('Wrong cache or chunk dispatch')
    if not rows[1]['cached'] or len({r['processed']+r['cached'] for r in rows[:5]}) != 1:
        raise ValueError('Missing cache control')


if __name__ == '__main__':
    signal.signal(signal.SIGALRM, client.deadline)
    signal.alarm(120)
    jobs = json.loads(Path(__file__).with_name('requests.json').read_text())
    print(json.dumps(list(probes(jobs)), indent=2))
