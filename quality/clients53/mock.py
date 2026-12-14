"""Synthetic Messages peer for the restricted Claude Code fixture."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
from time import sleep

from quality.clients53.claude import run

TASK = 'Read only fixture.txt. Return just the marker. Do not modify files or run commands.'
MARKER = 'CEDAR-243'
FOLLOW = 'Using that same read, give the three digits alone. Do not read files again.'


class Stub(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def event(self, kind, **fields):
        line = json.dumps(dict(type=kind,**fields))
        self.wfile.write(f'event: {kind}\ndata: {line}\n\n'.encode())
        self.wfile.flush()

    def do_POST(self):
        path = self.path.split('?')[0]
        payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.headers.get('Authorization') != 'Bearer mock-local-only':
            self.send_error(401)
            return
        if path == '/v1/messages/count_tokens':
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"input_tokens":256}')
            return
        if path != '/v1/messages':
            self.send_error(404)
            return
        messages = payload['messages']
        text = json.dumps(messages)
        read = MARKER in text
        resume = FOLLOW in text
        tools = [t['name'] for t in payload.get('tools',[])]
        self.server.calls.append(dict(model=payload['model'],stream=payload.get('stream'),
                                      tools=tools, budget=payload.get('max_tokens'),
                                      marker=read,resume=resume,error='"is_error": true' in text,
                                      task=TASK in text, length=len(messages)))
        if not tools:
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header('Content-Type','text/event-stream')
        self.end_headers()
        if self.server.pause:
            sleep(10)
            return
        self.event('message_start',message=dict(id='msg_local',type='message',role='assistant',
                   model='qwen4',content=[],stop_reason=None,stop_sequence=None,
                   usage=dict(input_tokens=256,output_tokens=0)))
        if len(messages)==1 and not resume and tools:
            self.event('content_block_start',index=0,content_block=dict(type='tool_use',
                       id='toolu_read1',name='Read',input={}))
            self.event('content_block_delta',index=0,delta=dict(type='input_json_delta',
                       partial_json=json.dumps(dict(file_path='fixture.txt'))))
            stop = 'tool_use'
        else:
            answer = (MARKER[-3:] if resume else MARKER) if read else 'DENIED'
            self.event('content_block_start',index=0,content_block=dict(type='text',text=''))
            self.event('content_block_delta',index=0,delta=dict(type='text_delta',text=answer))
            stop = 'end_turn'
        self.event('content_block_stop',index=0)
        self.event('message_delta',delta=dict(stop_reason=stop,stop_sequence=None),usage=dict(output_tokens=20))
        self.event('message_stop')


@contextmanager
def stub(pause=False):
    with ThreadingHTTPServer(('127.0.0.1',0), Stub) as server:
        server.calls = []
        server.pause = pause
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}',server.calls
        finally:
            server.shutdown()
            thread.join()


if __name__=='__main__':
    with stub() as (url, calls):
        result = run(url,TASK,FOLLOW,MARKER,timeout=15)
        print(calls)
        print(result['first_stats'],result.get('resumed_stats'))
        print(result['first']==MARKER,result['resumed']==MARKER[-3:])
