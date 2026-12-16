"""Isolated 32K comparison with interrupted synthetic responses. No answer logs."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen

if __package__:
    from jetson.reuse91 import verified
    from jetson.partial90 import trial as cases
else:
    import verified
    import cases

trial = verified.preview.trial


def request(prompt, *, cut=0, source=None):
    body = dict(model='qwen4', messages=[dict(role='user',content=cases.BASE+prompt)],
                temperature=0, seed=1, presence_penalty=1.5, cache_prompt=not cut,
                stream=True, max_tokens=320, chat_template_kwargs={'enable_thinking':False},
                ga1a_live=True)
    if source:
        body['ga1a_candidate'] = source
    req = Request('http://127.0.0.1:18094/v1/chat/completions', data=json.dumps(body).encode(),
                  headers={'Content-Type':'application/json'})
    parts = ''
    timing, stop = {}, None
    with urlopen(req, timeout=40) as response:
        for line in response:
            if not line.startswith(b'data: ') or line.strip()==b'data: [DONE]':
                continue
            event = json.loads(line[6:])
            timing.update(event.get('timings',{}))
            for choice in event['choices']:
                parts += choice['delta'].get('content') or ''
                stop = choice.get('finish_reason') or stop
                if cut and len(parts)>=cut and not stop:
                    return parts, {}, 'cancel'
    return parts, timing, stop


def run(index, arm):
    with (trial.OUT/'rows.jsonl').open('x') as out:
        for i, which in enumerate(cases.ORDER):
            name, cut, common, initial, final = cases.CASES[i//2]
            if trial.call('slots')[0]['is_processing']:
                raise RuntimeError('Slot busy')
            source, _, cancelled = request(common+initial, cut=cut)
            start = time.monotonic()
            while trial.call('slots')[0]['is_processing']:
                if time.monotonic()-start > 5:
                    raise RuntimeError('Cancellation stalled')
                time.sleep(.02)
            idle = time.monotonic()
            print('trial',i,which,name,flush=True)
            answer, timing, stop = request(common+final, source=source if which=='B' else None)
            end = time.monotonic()
            row = dict(case=name,arm=which,available=len(source),cancelled=cancelled=='cancel',
                       source_hash=sha256(source.encode()).hexdigest(),digest=sha256(answer.encode()).hexdigest(),
                       ok=cases.correct(name,answer),stop=stop,cached=timing['cache_n'],
                       fresh=timing['prompt_n'],tokens=timing['predicted_n'],gen_ms=timing['predicted_ms'],
                       release_ms=round((idle-start)*1000,1),wall_ms=round((end-start)*1000,1))
            out.write(json.dumps(row)+'\n')
            out.flush()


if __name__=='__main__':
    if Path.cwd()!=trial.ROOT or trial.OUT.parent!=trial.ROOT or not trial.OUT.name.startswith('reuse91-'):
        sys.exit('Use a fresh isolated trial directory')
    sys.path.insert(0, str(Path.home()/'.local/share/ga1a-os/current'))
    if sys.argv[1:] not in ([], ['--prefix-only']):
        sys.exit('Expected optional --prefix-only')
    trial.build(lambda source: verified.patch(source, prefix_only='--prefix-only' in sys.argv))
    trial.trial(0,'B',run)
