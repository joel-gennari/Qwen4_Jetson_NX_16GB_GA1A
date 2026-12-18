"""Offline-only inputs. Run detached under the existing verified owner lease."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import time

from ga1a_os import headless, terminal
from probe import MAP, stats, record, dispatch, source, fit
import peer

ORIGINAL = peer.LIBS
PIN = 'a5c4779c7e2c31408e065a17934c3ca000d3460a40cea450660454dd935515c9'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def ask(model, messages, private=None, reuse=False, transcript=None, *, penalty=1.5):
    payload = dict(model='qwen4', messages=messages, temperature=0, seed=1,
                   presence_penalty=penalty, max_tokens=1024, cache_prompt=reuse, stream=True,
                   qwen4_mode='coding', chat_template_kwargs=dict(enable_thinking=True),
                   reasoning_budget_tokens=512)
    path = '/v1/chat/completions'
    start = time.monotonic()
    with model.http(path+'/input_tokens',dict(payload,stream=False)) as resp:
        size = json.load(resp)['input_tokens']
    require(0 < size <= model.context-payload['max_tokens'], 'Input limit')
    answer = ''
    thought = done = False
    timing = finish = None
    with model.http(path,payload) as stream:
        for line in stream:
            if not line.startswith(b'data:'):
                continue
            if line[5:].strip() == b'[DONE]':
                done = True
                break
            event = json.loads(line[5:])
            timing = event.get('timings') or timing
            for choice in event.get('choices',[]):
                delta = choice['delta']
                thought |= bool(delta.get('reasoning_content') or delta.get('reasoning'))
                answer += delta.get('content') or ''
                finish = choice.get('finish_reason') or finish
    elapsed = round(time.monotonic()-start,3)
    require(done and timing and finish in ('stop','length') and thought, 'Bad stream')
    require(timing['cache_n']+timing['prompt_n']==size and (reuse or not timing['cache_n']), 'Accounting')
    answer = answer.strip()
    if transcript is not None:
        transcript.append(dict(role='assistant',content=answer))
    if private:
        with private.open('x') as out:
            out.write(answer)
    return dict(proposed=timing.get('draft_n',0), accepted=timing.get('draft_n_accepted',0),
                seconds=elapsed, tokens=size, cached=timing['cache_n'], prompt_ms=timing['prompt_ms'],
                generated=timing['predicted_n'], gen_ms=timing['predicted_ms'], finish=finish,
                sha256=sha256(answer.encode()).hexdigest())


def user(text):
    return dict(role='user',content=text)


def repairs(model, out):
    tasks = json.loads((out/'tasks.json').read_text())
    require(len(tasks)==20, 'Incomplete bank')
    for job in tasks:
        result = ask(model,[user(job['prompt'])],out/(job['name']+'.private'))
        record(dict(name=job['name'],**result))
    return len(tasks)


def retrieval(n, reuse, early=False):
    def exercise(model, out):
        first = source(n,'BLUE')
        changed = source(n,'GOLD')
        history = [user(changed),dict(role='assistant',content='RED JADE GOLD'),
                   user('Repeat the earlier start, middle and end codes. Only three words, separated by spaces.')]
        tests = [('fresh',[user(first)],'RED JADE BLUE'),
                 ('edit',[user(changed)],'RED JADE GOLD'),
                 ('follow',history,'RED JADE GOLD')]
        if early:
            tests.append(('replace',[user(changed.replace('start = RED','start = PINK'))],'PINK JADE GOLD'))
        for kind,messages,expected in tests:
            row = ask(model,messages,reuse=reuse and kind!='fresh')
            match = row['finish']=='stop' and row['sha256']==sha256(expected.encode()).hexdigest()
            record(dict(kind=kind,match=match,**row))
            require(match, 'Retrieval failure')
            if kind=='replace':
                require(row['cached']<100, 'Reused changed instruction')
        return len(tests)
    return exercise


def trace(index,reuse):
    def exercise(model,out):
        case = json.loads((out/'traces.json').read_text())[index]
        for kind in ('fresh','edit','follow'):
            if kind!='follow':
                messages = []
            messages.append(user(case[kind]))
            row = ask(model,messages,reuse=reuse and kind!='fresh',transcript=messages)
            record(dict(case=case['name'],kind=kind,**row))
        return 3
    return exercise


def qualification(model, out):
    count = repairs(model, out)
    task = json.loads((out/'long.json').read_text())
    result = ask(model,[user(task)],out/'long.private')
    record(dict(project=True,**result))
    require(result['tokens']==10795 and result['finish']=='stop','Long repair delivery')
    return count+1+capacity(model)


def capacity(model):
    n = fit(model)
    for kind,code in [('fresh','BLUE'),('edit','GOLD'),('repeat','GOLD')]:
        row = ask(model,[user(source(n,code))],reuse=kind!='fresh')
        match = row['finish']=='stop' and row['sha256']==sha256(('RED JADE '+code).encode()).hexdigest()
        record(dict(kind=kind,match=match,**row))
        require(row['tokens']==31721 and match,'Near-limit recall')
        require(kind=='fresh' or row['cached']>=31000,'Missed prefix')
    return 3


def compare(folder,check,out,batch,router):
    for i,arm in enumerate('ABBAAB'):
        label = arm+str(i//2)
        if arm=='A':
            launch(folder,check,out,label,128,0,trace(i//2,False))
        else:
            launch(folder,check,out,label,batch,2,trace(i//2,True),router)


def launch(folder, check, out, label, batch, checkpoints, workload, router=None, *,
           context=32768, mapping=MAP):
    libraries = ORIGINAL
    if router:
        lib, digest = router
        require(sha256(lib.read_bytes()).hexdigest()==digest,'Router changed')
        libraries = (*ORIGINAL[:-1],str(lib.relative_to(peer.ROOT)))
    work = folder/label
    work.mkdir()
    check()
    path = work/'server.log'
    flags = (*mapping, '--ctx-checkpoints',str(checkpoints),'-lv','4')
    with path.open('xb') as log, peer.running_ista(
            work,terminal,context,flags,log=log,batch=batch,libraries=libraries) as model:
        log_text = path.read_text()
        require(set(re.findall(r' n_(?:u)?batch += (\d+)',log_text))=={str(batch)},'Batch mismatch')
        record(dict(label=label, batch=batch, checkpoints=checkpoints,**stats(work)))
        requests = workload(model,out)
    summary = dict(label=label,**stats(work),**dispatch(path))
    text = path.read_text()
    summary.update(saves=text.count('created context checkpoint'), restores=text.count('restored context checkpoint'))
    record(summary)
    require(summary['min_mib']>=1300 and summary['max_c']<75, 'Guard margin')
    require(summary['routes']==summary['coding']==requests+1 and summary['four_rows']
            and summary['graph_hits']>0,'Dispatch')
    return summary


def build(out):
    peer.checked(sys.executable, '-IB', peer.MONITOR, str(out/'build.csv'),
                 'nice','-n','16',sys.executable,'-EsBu',str(out/'router.py'),timeout=360)
    lib = out/'candidate/libllama-server-impl.so'
    digest = (out/'candidate/digest').read_text()
    record(dict(router=digest))
    return lib,digest


def main():
    out = Path(sys.argv[1])
    with peer.pause_owner(headless) as (folder, check):
        if sys.argv[2]=='control':
            launch(folder,check,out,'control',128,0,repairs)
        elif sys.argv[2]=='screen':
            router = build(out)
            row = launch(folder,check,out,'batch256',256,2,retrieval(156,True,True),router)
            if row['min_mib']>=1630:
                launch(folder,check,out,'batch512',512,2,retrieval(156,True,True),router)
        elif sys.argv[2] in ('compare','qualify','confirm'):
            batch = int(sys.argv[3])
            require(batch in (256,512),'Unscreened batch')
            router = (peer.ROOT/'ista133/candidate/libllama-server-impl.so',PIN)
            if sys.argv[2] in ('compare','confirm'):
                compare(folder,check,out,batch,router)
            if sys.argv[2] in ('qualify','confirm'):
                launch(folder,check,out,'quality',batch,2,qualification,router)
        else:
            raise ValueError('Unknown trial')
    record(dict(restored=True))


if __name__=='__main__':
    main()
