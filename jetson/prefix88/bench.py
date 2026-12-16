"""Synthetic requests and board input samples. Never save model text or request JSON."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import threading
import time
from urllib.request import Request, urlopen

if __package__:
    from jetson.prefix88 import preview
else:
    import preview

trial = preview.trial
ORDER = 'ABBAAB'


def prompts():
    for scale, n in [('short',1), ('medium',33), ('long',86)]:
        notes = ''.join(f'Locker {j} is empty. ' for j in range(n))
        base = 'Answer only with the requested lowercase word. '+notes+'Return only the word '
        yield scale, 'ordinary', base+'silver.', 'silver', False
        yield scale, 'draft', base+'indigo.', 'indigo', True
        yield scale, 'edit', base+'green.', 'green', True
        yield scale, 'append', base+'green. No punctuation.', 'green', True
        yield scale, 'repeat', base+'green. No punctuation.', 'green', True
        yield scale, 'reverse', base.replace('empty','locked',1)+'red.', 'red', True
    yield 'route', 'edit', 'Edit this word to uppercase. Reply with only the result. maple', 'MAPLE', False


class Board:
    def __init__(self):
        label, = [p for p in Path('/sys/bus/i2c/drivers/ina3221').glob('*/hwmon/hwmon*/in*_label')
                  if p.read_text().strip()=='VDD_IN']
        channel = label.name[2:].split('_')[0]
        self.volts = label.with_name(f'in{channel}_input')
        self.amps = label.with_name(f'curr{channel}_input')
        self.done = threading.Event()
        self.samples = []

    def sample(self):
        watts = int(self.volts.read_text()) * int(self.amps.read_text()) / 1e6
        if not 0 < watts < 100:
            raise ValueError('Unexpected board reading')
        self.samples.append(watts)

    def run(self):
        while not self.done.wait(.08):
            self.sample()

    def measure(self, fn):
        self.sample()
        poll = threading.Thread(target=self.run)
        poll.start()
        start = time.monotonic()
        try:
            row = fn()
        finally:
            elapsed = time.monotonic()-start
            self.done.set()
            poll.join()
        if len(self.samples)<elapsed*5:
            raise ValueError('Too few energy samples')
        return dict(row,wall_ms=round(elapsed*1000,2),
                    joules=round(elapsed*sum(self.samples)/len(self.samples),3))


def measure(prompt, expected, kind, marked):
    body = dict(model='qwen4', messages=[dict(role='user', content=prompt)], temperature=0,
                presence_penalty=1.5, seed=1, stream=True, max_tokens=32,
                cache_prompt=kind not in ('ordinary','draft'), chat_template_kwargs={'enable_thinking':False})
    if marked:
        body['ga1a_live'] = True
    req = Request('http://127.0.0.1:18094/v1/chat/completions', data=json.dumps(body).encode(),
                  headers={'Content-Type':'application/json'})
    parts, timings, stop = [], {}, None
    with urlopen(req,timeout=35) as response:
        for line in response:
            if not line.startswith(b'data: ') or line.strip()==b'data: [DONE]':
                continue
            event = json.loads(line[6:])
            timings.update(event.get('timings',{}))
            for choice in event['choices']:
                parts.append(choice['delta'].get('content') or '')
                stop = choice.get('finish_reason') or stop
    answer = ''.join(parts)
    return dict(ok=answer.strip()==expected, digest=sha256(answer.encode()).hexdigest(),
                stop=stop, cached=timings['cache_n'],fresh=timings['prompt_n'],generated=timings['predicted_n'])


def abandon(prompt):
    body = dict(model='qwen4',messages=[dict(role='user',content=prompt)],stream=True,
                max_tokens=200,cache_prompt=True,ga1a_live=True,temperature=0,seed=1,
                chat_template_kwargs={'enable_thinking':False})
    req = Request('http://127.0.0.1:18094/v1/chat/completions',data=json.dumps(body).encode(),
                  headers={'Content-Type':'application/json'})
    with urlopen(req,timeout=30) as response:
        for line in response:
            if line.startswith(b'data: ') and line.strip()!=b'data: [DONE]':
                if any(c['delta'].get('content') for c in json.loads(line[6:])['choices']):
                    break
        else:
            raise ValueError('No partial answer')
    start = time.monotonic()
    while trial.call('slots')[0]['is_processing']:
        if time.monotonic()-start > 5:
            raise ValueError('Cancellation stalled')
        time.sleep(.02)
    return dict(release_ms=round((time.monotonic()-start)*1000,2))


def run(index, arm):
    with (trial.OUT/'rows.jsonl').open('a') as out:
        def record(size,kind,fn):
            row = Board().measure(fn)
            out.write(json.dumps(dict(index=index,arm=arm,size=size,kind=kind,**row))+'\n')
            out.flush()
        for size, kind, prompt, expected, marked in prompts():
            record(size, kind, lambda:measure(prompt,expected,kind,marked))
        notes = 'A lamp glows softly. '*70
        record('cancel','abandon',lambda:abandon(notes+'Write a long poem about the lamps.'))
        record('cancel','replace',lambda:measure(notes+'Reply only with the word lamp.', 'lamp','replace',True))


if __name__ == '__main__':
    if Path.cwd()!=trial.ROOT or trial.OUT.parent!=trial.ROOT or not trial.OUT.name.startswith('prefix88-'):
        sys.exit('Use a fresh isolated trial directory')
    sys.path.insert(0, str(Path.home()/'.local/share/ga1a-os/current'))
    trial.build(preview.patch)
    for i, arm in enumerate(ORDER):
        print('starting',i,arm,flush=True)
        trial.trial(i,arm,run)
        log = (trial.OUT/f'{i}.log').read_bytes()
        if not all(b'qwen4_route='+mode in log for mode in (b'coding',b'edits')):
            raise ValueError('Check dispatch')
        print('complete',i,arm,flush=True)
