"""Synthetic paired prompts. Retain final functions and counts only."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import urllib.request
from game import TASKS
import inventory

tasks=[(inventory.NAME,inventory.PROMPT,inventory.cases()),*TASKS]

def ask(prompt,mode,port,cap=3072,budget=1536):
    data=dict(model='qwen4',messages=[dict(role='user',content=prompt)],temperature=0,
              seed=1,cache_prompt=False,max_tokens=cap,stream=False)
    if mode!='default':
        data['chat_template_kwargs']={'enable_thinking':mode=='on'}
        if mode=='on': data['reasoning_budget_tokens']=budget
    url='http://127.0.0.1:%d/v1/chat/completions'%port
    request=urllib.request.Request(url,json.dumps(data).encode(),{'Content-Type':'application/json'})
    start=time.monotonic()
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request,timeout=360) as stream:
        response=json.load(stream)
    elapsed=time.monotonic()-start
    choice=response['choices'][0]
    message=choice['message']
    answer=message.get('content') or ''
    reasoning=bool(message.get('reasoning_content') or message.get('reasoning'))
    # Never archive reasoning, even if the runtime uses inline tags.
    if '</think>' in answer:
        reasoning=True
        answer=answer.rsplit('</think>',1)[1].strip()
    if '<think>' in answer:
        reasoning=True
        answer=answer.split('<think>')[0].strip()
    t=response['timings']
    return dict(mode=mode,thinking_observed=reasoning,wall_s=round(elapsed,3),
                finish=choice['finish_reason'],prompt=t['prompt_n'],generated=t['predicted_n'],
                generation_tps=round(t['predicted_per_second'],3),answer=answer)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,default=8094)
    p.add_argument('--probe',action='store_true')
    args=p.parse_args()
    if args.probe:
        for mode in ('default','off','on'):
            row=ask('Calculate 17 times 23. Reply only with the integer.',mode,args.port,320,224)
            answer=row.pop('answer').strip()
            print(json.dumps(dict(row,correct=answer=='391')),flush=True)
    else:
        for i,(name,prompt,cases) in enumerate(tasks):
            for mode in (('on','off') if i%2 else ('off','on')):
                row=ask(prompt,mode,args.port)
                print(json.dumps(dict(task=name,prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),**row)),flush=True)
