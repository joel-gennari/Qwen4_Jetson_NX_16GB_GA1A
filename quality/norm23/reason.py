"""Short reasoning on three identical synthetic repair requests."""
from pathlib import Path
import json
import signal
import sys
import time
import urllib.request

MODES = ('8','16','16a')


def prepare(path):
    from quality.budget21.run import payload
    jobs = [json.loads(line) for line in path.read_text().splitlines()][-3:]
    if [j['name'] for j in jobs]!=['walls_overflow','delay_refund','spare_keys_shelf']:
        raise ValueError('Wrong jobs')
    return [(j['name'],payload(j['text'],512)) for j in jobs]


def collect(prefix,mode):
    from trial20 import LOCAL, deadline, digest
    signal.signal(signal.SIGALRM,deadline)
    jobs = json.loads(Path(__file__).with_name('requests.json').read_text())
    start = MODES.index(mode)
    with open(prefix+'.private','x') as answers:
        for name,data in jobs[start:]+jobs[:start]:
            req = urllib.request.Request('http://127.0.0.1:18094/v1/chat/completions',
                                         json.dumps(data).encode(),{'Content-Type':'application/json'})
            begin = time.monotonic()
            observed = False
            final = ''
            stop = timing = None
            signal.alarm(240)
            with LOCAL.open(req,timeout=240) as stream:
                for line in stream:
                    if not line.startswith(b'data: '):
                        continue
                    if line.strip()==b'data: [DONE]':
                        break
                    event = json.loads(line[6:])
                    if event.get('error'):
                        raise RuntimeError('Stream error')
                    timing = event.get('timings') or timing
                    for choice in event.get('choices',[]):
                        delta = choice.get('delta',{})
                        if delta.get('reasoning_content') or delta.get('reasoning'):
                            observed = True
                        final += delta.get('content') or ''
                        stop = choice.get('finish_reason') or stop
            signal.alarm(0)
            elapsed = round(time.monotonic()-begin,4)
            if not observed or not timing or timing.get('cache_n')!=0 or stop not in ('length','stop'):
                raise RuntimeError('Unexpected thinking, timing, cache or stop')
            print(json.dumps(final),file=answers,flush=True)
            print(json.dumps(dict(name=name,mode=mode,observed=observed,finish=stop,wall_s=elapsed,
                prompt_sha256=digest(data['messages'][0]['content']),answer_sha256=digest(final),
                tokens=timing['predicted_n'],generation_ms=timing['predicted_ms'],
                prompt_tokens=timing['prompt_n'],cached=timing['cache_n'])),flush=True)


if __name__=='__main__':
    if len(sys.argv)==2:
        print(json.dumps(prepare(Path(sys.argv[1]))))
    else:
        collect(*sys.argv[1:])
