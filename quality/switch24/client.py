"""Check the actual number of proposed tokens on an idle single-slot server."""
import hashlib
import json
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.request

HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
CASES = [
    ('Write the integers from 1 through 10 as a single JSON array. Reply only with the array.',list(range(1,11))),
    ('Edit the following JSON array by replacing its first element with 2. Return only the JSON array.\n'
     '[1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23]',[2,*range(3,24,2)]),
    ('Write the integers from 20 through 29 as a single JSON array. Reply only with the array.',list(range(20,30)))
]
SCHEDULE = [(i,n) for i in range(3) for n in ((0,None) if i==1 else (None,0))]


def job(i,n,lab):
    prompt=CASES[i][0]
    data=dict(messages=[dict(role='user',content=prompt)],model='qwen4',cache_prompt=False,
              temperature=0,seed=1,max_tokens=80,stream=True,chat_template_kwargs=dict(enable_thinking=False))
    if n is not None:
        if lab:
            data['qwen4_depth']=n
        else:
            data.update({'speculative.n_max':0,'speculative.type':'none'})
    return data


def verdict(i,answer):
    try:
        values=json.loads(answer)
    except ValueError:
        return 'format'
    if not isinstance(values,list) or any(type(v) is not int for v in values):
        return 'format'
    return 'pass' if values==CASES[i][1] else 'wrong'


def probe(lab,log,pid):
    base='http://127.0.0.1:'+('18094' if lab else '8094')+'/'
    def request(name,data=None):
        body=None if data is None else json.dumps(data).encode()
        req=urllib.request.Request(base+name,body,headers={'Content-Type':'application/json'})
        return HTTP.open(req,timeout=100)
    def get(name):
        with request(name) as r:
            return json.load(r)
    identity=Path(f'/proc/{pid}/stat')
    since=identity.read_text().split()[21]
    props=get('props')
    if (props.get('qwen4_depth_max')!=(4 if lab else None)
            or props['default_generation_settings']['n_ctx']!=32768):
        raise RuntimeError('Wrong capability or context')
    if lab:
        for bad in [-1,5,1.5,False,'1',None]:
            try:
                with request('v1/chat/completions',dict(job(0,None,lab),qwen4_depth=bad)) as stream:
                    stream.read()
            except urllib.error.HTTPError as error:
                print(json.dumps(dict(invalid=bad,http=error.code)),flush=True)
                continue
            raise RuntimeError('Unexpected successful response to invalid depth')
    def run(i,n,tag):
        slots=get('slots')
        if len(slots)!=1 or slots[0]['is_processing'] is not False:
            raise RuntimeError('Not idle')
        offset=log.stat().st_size
        data=job(i,n,lab)
        started=time.monotonic()
        output=''
        timings=stop=None
        with request('v1/chat/completions',data) as stream:
            for line in stream:
                if not line.startswith(b'data: '):
                    continue
                if line.strip()==b'data: [DONE]':
                    break
                event=json.loads(line[6:])
                if event.get('error'):
                    raise RuntimeError('Model failed')
                timings=event.get('timings') or timings
                for choice in event.get('choices',[]):
                    delta=choice.get('delta',{})
                    if delta.get('reasoning') or delta.get('reasoning_content'):
                        raise RuntimeError('Unexpected thinking')
                    output+=delta.get('content') or ''
                    stop=choice.get('finish_reason') or stop
        wall_s=time.monotonic()-started
        if not timings or timings['cache_n'] or not stop:
            raise RuntimeError('Missing timings or cache hit')
        row=dict(tag=tag,case=i,depth=n,wall_s=round(wall_s,5),finish=stop,
                 verdict='cutoff' if stop=='length' else verdict(i,output),
                 digest=hashlib.sha256(output.encode()).hexdigest(),prompt_tokens=timings['prompt_n'],
                 cached=timings['cache_n'],generated=timings['predicted_n'],generation_ms=timings['predicted_ms'],
                 proposed=timings.get('draft_n',0),accepted=timings.get('draft_n_accepted',0))
        if identity.read_text().split()[21]!=since:
            raise RuntimeError('Process changed')
        for _ in range(50):
            with log.open('rb') as f:
                f.seek(offset)
                lines=f.read()
            routes=re.findall(rb'qwen4_route=(\w+)',lines)
            counters=re.findall(rb'qwen4_depth=(-?\d+) rounds=(\d+) peak=(\d+) proposed=(\d+) accepted=(\d+)',lines)
            if routes and (not lab or counters):
                break
            time.sleep(.02)
        if len(routes)!=1:
            raise RuntimeError('Route mismatch')
        row['route']=routes[0].decode()
        if lab:
            counts,=counters
            cap,rounds,peak,total,accepted=map(int,counts)
            if (cap,total,accepted)!=(-1 if n is None else n,row['proposed'],row['accepted']):
                raise RuntimeError('Control or counter mismatch')
            row.update(rounds=rounds,peak=peak)
        print(json.dumps(row),flush=True)
    run(0,None,'warmup')
    for i,n in SCHEDULE:
        run(i,n,'pair')
    if lab:
        for n in (1,2,3,4):
            run(0,n,'width')
    run(1,None,'return')
    print(json.dumps(dict(same_process=identity.read_text().split()[21]==since,
                          health=get('health')['status'],context=32768,lab=lab)),flush=True)


if __name__=='__main__':
    probe(sys.argv[1]=='lab',Path(sys.argv[2]),int(sys.argv[3]))
