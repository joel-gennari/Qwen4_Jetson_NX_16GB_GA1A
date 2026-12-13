"""Single-user chat. Project retrieval runs on the helper host. No third-party services."""
import argparse
from contextlib import nullcontext
import signal
import hashlib
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
import urllib.request

HERE=Path(__file__).resolve().parent
for part in ('project_context','index','memory'):
    sys.path.insert(0,str(HERE.parent/part))
from scope import render_bundle
from retrieval import retrieve
from semantic import clear_cache
import project_memory as memory
import thinking
import reported_failure
import lab as experiments
import resident
import answer_check
import power

JETSON='http://127.0.0.1:8094/'
local=urllib.request.build_opener(urllib.request.ProxyHandler({}))

def post(endpoint,data):
    req=urllib.request.Request(JETSON+endpoint,json.dumps(data).encode(),{'Content-Type':'application/json'})
    return local.open(req,timeout=480)

def capacity(*,check_resident=False, check_batch=False):
    # Read on Send only. A profile switch can change the context mid-session.
    with local.open(JETSON+'props',timeout=60) as response:
        props=json.load(response)
        if check_resident and props.get('qwen4_depth_max')!=4:
            raise RuntimeError('Resident server unavailable. Restart the helper.')
        if check_batch and (props.get('qwen4_prompt_batch_max')!=1024 or
                            props.get('qwen4_prompt_batch_auto_max')!=512):
            raise RuntimeError('Adaptive batching unavailable. Restart the resident helper.')
        value=props['default_generation_settings']['n_ctx']
    if not isinstance(value,int) or value<=2048:
        raise ValueError('Could not determine available context.')
    return value

def prompt_batch(timings):
    """Check actual prefill dispatch. A cached request can process only its suffix."""
    batch=timings.get('qwen4_prompt_batch')
    chunks=timings.get('qwen4_prompt_chunks')
    peak=timings.get('qwen4_prompt_peak')
    cached=timings.get('cache_n')
    count=timings.get('prompt_n')
    if (any(type(x) is not int for x in (batch,chunks,peak,cached,count)) or
            cached<0 or chunks<1 or not 1<=peak<=batch or not peak<=count<=chunks*peak or
            batch!=(128 if 128<count+cached<=512 else 1024) or (batch==128 and cached)):
        raise RuntimeError('Could not confirm the requested prompt batch. Check the resident server.')
    return dict(limit=batch,chunks=chunks,peak=peak)


class Chat:
    def __init__(self,root,power_reader=None,session=None):
        self.root=root
        self.power_reader=power_reader
        self.power_lock=threading.Lock()
        self.auto_trial=os.environ.get("QWEN4_EXPERIMENTAL_AUTO")=="1"
        self.low_trial=os.environ.get("QWEN4_EXPERIMENTAL_LOW")=="1"
        self.session=session
        self.batch_available=getattr(session,'adaptive',False) is True
        self.lab_available=session is None and experiments.available()
        self.history=[]
        self.reviews={}
        self.pending_review=None
        self.lock=threading.Lock()
        self.source={}
        self.transcript=[]
        self.proposals=[]

    def state(self):
        return dict(name=self.root.name if self.root else 'Chat',project=self.root is not None,
                    batch_available=self.batch_available,
                    power_status=self.power_reader is not None,lab_available=self.lab_available,resident=self.session is not None,
                    auto_trial=self.auto_trial,low_trial=self.low_trial,
                    notes=memory.list_notes(self.root) if self.root else [],
                    review_id=self.pending_review[0] if self.pending_review else None,
                    turns=len(self.history)//2,transcript=self.transcript,reviews=self.reviews,proposals=self.proposals)

    def plan(self,question,mode,think=False,lab='off',verify=False,adaptive=False):
        if not isinstance(adaptive,bool) or (adaptive and not self.batch_available):
            raise ValueError('Adaptive batching requires the updated 32K resident session.')
        if not isinstance(verify,bool) and verify!='short':
            raise ValueError('Choose whether to check the answer.')
        if self.session is not None:
            if self.session.poll() is not None:
                raise RuntimeError('The resident session ended. Restart the helper.')
            if lab not in ('off','direct'):
                raise ValueError('This model mode requires the separate lab launcher.')
        elif lab!='off' and (not self.lab_available or lab not in experiments.MODES):
            raise ValueError('This experimental mode is unavailable. Check the private runtime or choose ordinary chat.')
        if not isinstance(question,str) or not question.strip() or len(question.encode())>16384:
            raise ValueError('Enter a question under 16 KiB.')
        if think=='auto' and not self.auto_trial:
            raise ValueError('Automatic thinking is experimental. Select a manual budget.')
        if think=='low' and not self.low_trial:
            raise ValueError('Native Low is experimental. Select a manual budget.')
        # Native effort is independent of the cap. Leave the frozen selector intact.
        if think=='failure':
            selected=reported_failure.select(question,followup=bool(self.history))
        else:
            selected=thinking.select(question,'full' if think=='low' else think)
        sizes={'focus':(10000,4),'wide':(46000,8),'related':(10000,4),'off':(0,0)}
        if mode not in sizes or (self.root is None and mode!='off'): raise ValueError('Choose a search size.')
        budget,limit=sizes[mode]
        result=retrieve(self.root,question,budget,limit,expand=mode=='related') if budget else {'selection':[]}
        files=[]
        for row in result['selection']:
            text=render_bundle(self.root,dict(selection=[row]))
            key=hashlib.sha256(text.encode()).hexdigest()
            files.append(dict(row,key=key,text=text,reused=key==self.source.get(row['path'])))
        notes=memory.recent(self.root,question) if self.root else ''
        # Pack only new excerpts into the next user turn. Keep prior turns byte-stable.
        body='\n'.join(f['text'] for f in files if not f['reused'])
        msg='\n\n'.join(x for x in [body,notes,question] if x)
        meta=dict(effort='low' if think=='low' else selected,budget=thinking.BUDGETS[selected],files=files,
                  indexed=result.get('indexed_files'),seconds=result.get('seconds'),
                  semantic=result.get('semantic'),related=result.get('semantic_added',0),
                  notes=notes,bytes=len(msg.encode()),digest=hashlib.sha256(msg.encode()).hexdigest())
        if lab!='off':
            meta['lab']=lab
            meta['resident']=self.session is not None
            meta['digest']=hashlib.sha256((lab+'\0'+msg).encode()).hexdigest()
        if verify:
            meta['verify']=verify
            meta['digest']=hashlib.sha256((str(verify)+'\0'+meta['digest']).encode()).hexdigest()
        if adaptive:
            meta['adaptive']=True
            meta['digest']=hashlib.sha256(('adaptive\0'+meta['digest']).encode()).hexdigest()
        return msg,meta

    def ask(self,question,mode,emit,preview=None,think=False,lab='off',verify=False,adaptive=False):
        begun=time.monotonic()
        msg,meta=self.plan(question,mode,think,lab,verify,adaptive)
        planned=time.monotonic()
        if preview and preview!=meta['digest']:
            raise ValueError('The context changed. Preview again before sending.')
        emit(dict(context=meta))
        candidates=memory.suggest(question,[r['text'] for r in memory.list_notes(self.root)]) if self.root else []
        messages=[*self.history,dict(role='user',content=msg)]
        # Count with the deployed tokenizer before generation. Reserve template overhead
        # and the reply allowance. Never silently discard conversation turns.
        counting=time.monotonic()
        with post('tokenize',dict(content='\n'.join(m['content'] for m in messages),add_special=False)) as response:
            total=len(json.load(response)['tokens'])+64*len(messages)+128
        counted=time.monotonic()
        isolated=lab!='off' and self.session is None
        if adaptive:
            limit=capacity(check_resident=True,check_batch=True)
        elif self.session is not None:
            limit=capacity(check_resident=True)
        else:
            limit=4096 if isolated else capacity()
        checked=time.monotonic()
        cap=3072 if meta['budget'] else 2048
        if total>limit-cap:
            if isolated:
                raise ValueError('The experiment needs a shorter prompt. Start a new chat and choose No new files.')
            raise ValueError('Context full. Start a new chat or switch to focused search.')
        emit(dict(tokens=total,capacity=limit))
        start=time.monotonic()
        output=[]
        timings={}
        stop=None
        payload=dict(model='qwen4',messages=messages,cache_prompt=True,
                     max_tokens=cap,temperature=0,stream=True,seed=1)
        payload['chat_template_kwargs']={'enable_thinking':bool(meta['budget'])}
        if meta['budget']:
            payload['reasoning_budget_tokens']=meta['budget']
        if meta['effort']=='low':
            payload['reasoning_effort']='low'
        observed=False
        first=None
        if self.session is not None and lab=='direct':
            payload.update(qwen4_depth=0,cache_prompt=False)
        if adaptive:
            payload['qwen4_prompt_batch']='auto'
        request=(experiments.completion(lab,payload) if isolated else post('v1/chat/completions',payload))
        with request as stream:
            for raw in stream:
                if not raw.startswith(b'data: '): continue
                if raw.strip()==b'data: [DONE]':
                    if isolated:
                        emit(dict(restoring=True))
                    break
                data=json.loads(raw[6:])
                if data.get('error'): raise RuntimeError('Generation failed. Check the Jetson connection.')
                timings=data.get('timings') or timings
                for choice in data.get('choices',[]):
                    chunk=choice.get('delta',{})
                    if not observed and (chunk.get('reasoning_content') or chunk.get('reasoning')):
                        observed=True
                        emit(dict(thinking=True))
                    delta=chunk.get('content')
                    if delta:
                        if first is None and delta.strip():
                            first=round(time.monotonic()-begun,3)
                        output.append(delta)
                        emit(dict(delta=delta))
                    stop=choice.get('finish_reason') or stop
        if self.session is not None and lab=='direct' and timings.get('draft_n',0):
            raise RuntimeError('Unexpected speculation on a direct reply.')
        if not output or not stop: raise RuntimeError('Incomplete response. Retry your request.')
        batch=prompt_batch(timings) if adaptive else None
        answer=''.join(output)
        result=None
        if verify:
            if stop in ('stop','length') and answer.strip():
                emit(dict(checking=True))
            result=answer_check.review(msg,answer,stop,post,capacity,short=verify=='short')
            self.reviews[len(self.transcript)]=result
        self.pending_review=(secrets.token_hex(16),stop) if (
            not verify and stop in ('stop','length') and answer.strip()) else None
        self.history=messages+[dict(role='assistant',content=answer)]
        self.transcript.append([question,answer])
        self.source.update({f['path']: f['key'] for f in meta['files']})
        self.proposals=candidates
        end=time.monotonic()
        stages=dict(plan_s=round(planned-begun,3),tokenize_s=round(counted-counting,3),
                    capacity_s=round(checked-counted,3),prompt_ms=timings.get('prompt_ms'),
                    first_final_s=first,total_s=round(end-begun,3))
        emit(dict(done=stop,lab=lab,prompt_batch=batch,review=result,review_id=self.pending_review[0] if self.pending_review else None,
                  thought=observed,proposals=candidates,elapsed=round(end-start,2),stages=stages,rate=timings.get('predicted_per_second'),
                  prompt=timings.get('prompt_n'),cached=timings.get('cache_n')))

    def action(self,data,emit):
        op=data.get('op')
        if op=='power_status':
            if self.power_reader is None or set(data)!={'op'}:
                raise ValueError('Power status is unavailable or the request is invalid.')
            return emit(dict(power=self.power_reader()))
        if self.root is None and op in ('save','forget','dismiss'):
            raise ValueError('No project is open.')
        if op=='review':
            if (set(data)!={'op','review_id'} or not self.pending_review or
                    data['review_id']!=self.pending_review[0]):
                raise ValueError('This reply is no longer available to check. Reload the chat.')
            if self.session is not None and self.session.poll() is not None:
                raise RuntimeError('The resident session ended. Restart the helper.')
            emit(dict(checking=True))
            request,answer=self.history[-2:]
            result=answer_check.review(request['content'],answer['content'],self.pending_review[1],
                                       post,capacity,short=True)
            self.pending_review=None
            self.reviews[len(self.transcript)-1]=result
            return emit(dict(reviewed=result))
        if op in ('preview','send'):
            options=dict(think=data.get('think',False),lab=data.get('lab','off'),
                         verify=data.get('verify',False),adaptive=data.get('adaptive',False))
            if op=='send':
                return self.ask(data['question'],data['mode'],emit,data.get('preview'),**options)
            return emit(dict(context=self.plan(data['question'],data['mode'],**options)[1]))
        if op in ('reset','forget'): clear_cache()
        if op=='dismiss':
            self.proposals=[s for s in self.proposals if s!=data['text']]
        elif op=='reset':
            self.history=[]
            self.source={}
            self.pending_review=None
            self.reviews.clear()
            self.transcript=[]
            self.proposals=[]
        elif op=='save':
            memory.remember(self.root,data['text'],data.get('kind','note'),scope=data.get('scope'))
            self.proposals=[s for s in self.proposals if s!=data['text'] and s!=data.get('original')]
        elif op=='forget':
            memory.forget(self.root,data['id'])
            self.history=[]
            self.source={}
            self.pending_review=None
            self.reviews.clear()
            self.transcript=[]
            self.proposals=[]
        elif op!='state':
            raise ValueError('Unknown action')
        emit(self.state())

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass

    def headers_for(self,kind):
        self.send_response(200)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()

    def do_GET(self):
        files={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/app.css':('app.css','text/css')}
        if self.headers.get('Host')!=self.server.host or self.path not in files:
            return self.send_error(404)
        filename,kind=files[self.path]
        self.headers_for(kind)
        self.wfile.write((HERE/filename).read_bytes())

    def do_POST(self):
        if (self.path!='/api' or self.headers.get('Host')!=self.server.host or
            self.headers.get('Origin')!=self.server.origin or
            not secrets.compare_digest(self.headers.get('X-Session','').encode(),self.server.key.encode())):
            return self.send_error(403)
        size=self.headers.get('Content-Length','')
        if not size.isdecimal() or int(size)>100000: return self.send_error(413)
        self.headers_for('application/x-ndjson')
        def emit(row):
            self.wfile.write(json.dumps(row).encode()+b'\n')
            self.wfile.flush()
        try:
            body=json.loads(self.rfile.read(int(size)))
            chat=self.server.chat
            # Board telemetry reads no conversation state and stays available during generation.
            lock=chat.power_lock if body.get('op')=='power_status' else chat.lock
            if not lock.acquire(False): return emit(dict(error='Another request is active.'))
            try: chat.action(body,emit)
            finally: lock.release()
        except (BrokenPipeError,ConnectionResetError):
            return
        except (ValueError,RuntimeError) as ex:
            emit(dict(error=str(ex)))
        except Exception as ex:
            emit(dict(error=f'{type(ex).__name__}. Check your project, the index and the Jetson connection.'))

def serve(root, *, power_reader=None, session=None):
    http=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    http.chat=Chat(root,power_reader,session)
    http.key=secrets.token_urlsafe(32)
    http.host=f'127.0.0.1:{http.server_port}'
    http.origin='http://'+http.host
    return http

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path,nargs='?')
    parser.add_argument('--resident',action='store_true')
    args=parser.parse_args()
    root=None
    if args.root is not None:
        root=Path(subprocess.check_output(['git','-C',str(args.root),'rev-parse','--show-toplevel'],text=True).strip()).resolve()
    if args.resident:
        JETSON=resident.URL
        def shutdown(*_):
            raise KeyboardInterrupt
        signal.signal(signal.SIGHUP,shutdown)
        signal.signal(signal.SIGTERM,shutdown)
    try:
        with resident.session() if args.resident else nullcontext() as session, \
                serve(root,power_reader=lambda: power.read(remote=True),session=session) as http:
            print('Chat is open on this Mac. Press Control-C here to close it.')
            subprocess.run(['open','http://'+http.host+'/#'+http.key],check=True)
            http.timeout=1
            while session is None or session.poll() is None:
                http.handle_request()
    except KeyboardInterrupt:
        pass
    except RuntimeError as error:
        parser.error(str(error))
