"""Loopback-only measured requests. Discard reasoning and free text."""
from hashlib import sha256
import json
import re
import time
from urllib.request import Request, urlopen

URL = 'http://127.0.0.1:18094/v1/chat/completions'


def post(path, body):
    return urlopen(Request(URL+path, json.dumps(body).encode(),
                           {'Content-Type':'application/json'}), timeout=120)


def request(job):
    think = job['budget'] != 0
    body = dict(model='qwen4', messages=[dict(role='user',content=job['prompt'])],
                temperature=0, seed=1, presence_penalty=1.5, max_tokens=job['limit'],
                cache_prompt=False, stream=True, qwen4_mode='coding',
                chat_template_kwargs=dict(enable_thinking=think))
    if think:
        body['reasoning_budget_tokens'] = job['budget']
    return body


def parse(stream):
    text = ''
    thought = False
    timings = finish = None
    for line in stream:
        if not line.startswith(b'data: '):
            continue
        if line.strip() == b'data: [DONE]':
            if timings and finish in ('stop','length'):
                return text.strip(),thought,timings,finish
            break
        event = json.loads(line[6:])
        if event.get('error'):
            raise ValueError('Generation failure')
        timings = event.get('timings') or timings
        for choice in event.get('choices',[]):
            delta = choice.get('delta',{})
            thought |= bool(delta.get('reasoning_content') or delta.get('reasoning'))
            text += delta.get('content') or ''
            finish = choice.get('finish_reason') or finish
    raise ValueError('Incomplete response')


def measure(job, log):
    body = request(job)
    with post('/input_tokens',dict(body,stream=False)) as response:
        count = json.load(response)['input_tokens']
    if not 0 < count <= 2048-job['limit']:
        raise ValueError('Input size')
    offset = log.stat().st_size
    start = time.monotonic()
    with post('',body) as response:
        answer,thought,t,finish = parse(response)
    seconds = time.monotonic()-start
    with log.open('rb') as f:
        f.seek(offset)
        routes = re.findall(rb'qwen4_route=(\w+)',f.read())
    if routes != [b'coding'] or t['cache_n'] or t['prompt_n'] != count:
        raise ValueError('Unexpected routing or prompt accounting')
    pattern = r'[A-D]' if job['kind']=='patch' else r'(?:0|[1-9][0-9]{0,8})'
    value = answer if re.fullmatch(pattern,answer) else None
    row = {k:v for k,v in job.items() if k!='prompt'}
    row.update(prompt_sha256=sha256(job['prompt'].encode()).hexdigest(),
               seconds=round(seconds,5), thought=thought, finish=finish, input=count,
               route='coding', cache=t['cache_n'], generated=t['predicted_n'], value=value)
    print(json.dumps(row),flush=True)
    if job['kind']=='smoke' and (value!='7' or finish!='stop' or thought!=bool(job['budget'])):
        raise ValueError('Check response or thinking signal')
