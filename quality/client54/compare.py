"""One predeclared client and task at a time. No generated command or edit is forwarded."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import threading

from quality.clients53 import claude
from quality.client54 import cline, mock, tasks, transport
from quality.loop51.campaign import private, write


def require(test, code):
    if not test:
        raise ValueError(code)


def count(api, route, body):
    suffix = '/count_tokens' if route=='v1/messages' else '/input_tokens'
    response = api(route+suffix,dict(body,stream=False))
    require(response['status']==200,'count_failed')
    n = response['data']['input_tokens']
    require(type(n) is int and 0<n<=32768-3072,'context')
    return n


def read_args(events):
    tools = [e for e in events if 'tool' in e]
    require(len(tools)==1 and tools[0]['tool']=='Read','tool_name')
    partial = ''.join(e.get('part','') for e in events)
    args = json.loads(partial) if partial else tools[0]['args']
    require(type(args) is dict and set(args)=={'file_path'} and
            re.fullmatch(r'(?:\./|/private/tmp/client-[a-z0-9_]+/project/)?fixture\.txt',args['file_path']),
            'tool_path')
    return args


def validated(result, native, phase):
    require(result['status']==200 and not result['thought'],'generation_failed')
    events = result['events']
    stops = [e['stop'] for e in events if 'stop' in e]
    value = ''.join(e.get('text','') for e in events).strip()
    if native:
        if phase==0:
            require(stops==['tool_use'],'no_read')
            return read_args(events)
        require(stops==['end_turn'] and not any('tool' in e for e in events),'extra_tool')
    elif phase==0:
        require(stops==['stop'] and re.fullmatch(
            r'<read_file>\s*<path>\s*(?:\./)?fixture\.txt\s*</path>\s*(?:<task_progress>[^<>]{0,2048}</task_progress>\s*)?</read_file>',value),
            'not_single_read')
        return value
    else:
        require(stops==['stop'] and re.fullmatch(
            r'<attempt_completion>\s*<result>[^<>]{1,2048}</result>\s*(?:<task_progress>[^<>]{0,2048}</task_progress>\s*)?</attempt_completion>',value),
            'invalid_completion')
    require(0<len(value)<=4096,'missing_answer')
    return value


class Broker(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def event(self, kind, **fields):
        value = json.dumps(dict(type=kind,**fields))
        self.wfile.write(f'event: {kind}\ndata: {value}\n\n'.encode())

    def native(self, value, usage):
        self.send_response(200)
        self.send_header('Content-Type','text/event-stream')
        self.end_headers()
        self.event('message_start',message=dict(id='msg_'+secrets.token_hex(6),type='message',
                   role='assistant',model='qwen4',content=[],stop_reason=None,stop_sequence=None,
                   usage=dict(input_tokens=usage['input_tokens'],output_tokens=0)))
        if type(value) is dict:
            block = dict(type='tool_use',id='toolu_fixture',name='Read',input={})
            delta = dict(type='input_json_delta',partial_json=json.dumps(value))
            stop = 'tool_use'
        else:
            block = dict(type='text',text='')
            delta = dict(type='text_delta',text=value)
            stop = 'end_turn'
        self.event('content_block_start',index=0,content_block=block)
        self.event('content_block_delta',index=0,delta=delta)
        self.event('content_block_stop',index=0)
        self.event('message_delta',delta=dict(stop_reason=stop,stop_sequence=None),
                   usage=dict(output_tokens=usage['output_tokens']))
        self.event('message_stop')

    def do_POST(self):
        lab = self.server
        if self.headers.get('Authorization')!='Bearer '+lab.key:
            return self.send_error(401)
        size = int(self.headers.get('Content-Length',0))
        if not 0<size<1024*1024:
            return self.send_error(413)
        data = json.loads(self.rfile.read(size))
        route = self.path.split('?')[0].lstrip('/')
        if lab.native and not data.get('tools'):
            lab.aux += 1
            return self.send_error(400)
        with lab.lock:
            if lab.failure:
                return self.send_error(400)
            try:
                self.forward(route,data)
            except (ValueError,KeyError,TypeError,RuntimeError,OSError) as err:
                reason = str(err)
                lab.failure = reason if re.fullmatch('[a-z_]{1,32}',reason) else type(err).__name__
                self.send_error(400)

    def forward(self, route, data):
        lab = self.server
        phase = len(lab.calls)
        require(phase<3,'extra_request')
        native = lab.native
        require(route==('v1/messages' if native else 'v1/chat/completions'),'unknown_route')
        require(data['stream'] is True,'bad_request')
        text = json.dumps(data['messages'])
        require(lab.task.question in text,'lost_task')
        found = lab.task.fixture.splitlines()[0] in text
        require(found==(phase>0),'file_result')
        require((lab.task.followup in text)==(phase==2),'resume')
        if native:
            require([t['name'] for t in data['tools']]==['Read'],'tools')
            body = {k:data[k] for k in ('system','messages','tools') if k in data}
        else:
            require(not data.get('tools'),'tools')
            body = dict(messages=data['messages'],chat_template_kwargs={'enable_thinking':False})
        body.update(model='qwen4',stream=True,temperature=0,seed=1,max_tokens=3072)
        row = dict(read_seen=found,followup=phase==2)
        lab.calls.append(row)
        row['count'] = count(lab.api,route,body)
        result = lab.api('ga1a', data) if lab.guided else lab.api(route, body)
        value = validated(result,native,phase)
        row['valid'] = True
        if native:
            self.native(value,result['usage'])
        else:
            mock.completion(self,value)


def run(root, name, task, *, idle_resume=False):
    if idle_resume and name!='ga1a':
        raise ValueError('Idle resume is a separate GA1A integration test only.')
    key = secrets.token_urlsafe(24)
    with ThreadingHTTPServer(('127.0.0.1',0),Broker) as lab:
        lab.native = name=='claude'
        lab.guided = name=='ga1a'
        lab.key,lab.task,lab.lock = key,task,threading.Lock()
        lab.api,lab.failure,lab.aux,lab.calls = transport.Live(root),None,0,[]
        threading.Thread(target=lab.serve_forever,daemon=True).start()
        try:
            runner = claude.run if lab.native else cline.run
            report = runner(f'http://127.0.0.1:{lab.server_port}',task.question,
                            task.followup,task.fixture,key=key,timeout=480,
                            **({'before_resume':transport.idle_break} if idle_resume else {}))
        finally:
            lab.shutdown()
        with lab.lock:
            return dict(client=name,task=task.name,failure=lab.failure,
                        calls=lab.calls,guard=lab.api.guards,requests=lab.api.rows,
                        first=report['first'].strip()==task.expected,
                        resumed=report['resumed'].strip()==task.second,
                        first_s=report['first_s'],resumed_s=report['resumed_s'],
                        blocked_auxiliary=lab.aux, pause_s=report.get('pause_s'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('client',choices=['claude','cline','ga1a'])
    parser.add_argument('task',choices=[t.name for t in [tasks.PROBE,*tasks.TASKS]])
    parser.add_argument('--idle-resume',action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    root=private(args.work)
    task=next(t for t in [tasks.PROBE,*tasks.TASKS] if t.name==args.task)
    result=run(root,args.client,task,idle_resume=args.idle_resume)
    write(root/'result.json',result)
    if result["failure"] in ("guarded_batch_failed", "headroom", "RuntimeError"):
        raise SystemExit("Check device health before another task")
    print({k:v for k,v in result.items() if k not in ('guard','requests')})
