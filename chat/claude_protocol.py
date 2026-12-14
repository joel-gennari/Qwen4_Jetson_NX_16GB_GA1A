"""Private read-only Messages broker. Validate the complete tool call before release."""
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
import socket
import threading


LIMIT = 3072
CONTEXT = 32768
MAX_BODY = 1024 * 1024
MESSAGES = '/v1/messages'
COUNT = MESSAGES+'/count_tokens'


class Rejected(ValueError):
    """A fixed public-facing reason, never a raw provider error."""


def require(ok, message='Unsupported Claude Code request or response.'):
    if not ok:
        raise Rejected(message)


def visible(stream, allowed):
    """Return approved tool arguments or plain text only. Buffering prevents partial tool calls."""
    calls, fragments, stops, parts = [], [], [], []
    usage, ended, size = {}, False, 0
    for line in stream:
        size += len(line)
        require(size <= MAX_BODY)
        if not line.startswith(b'data: ') or line.strip() == b'data: [DONE]':
            continue
        event = json.loads(line[6:])
        require('error' not in event and not ended)
        block = event.get('content_block',{})
        delta = event.get('delta',{})
        usage.update(event.get('message',{}).get('usage',{}))
        usage.update(event.get('usage',{}))
        if block:
            require(block['type'] in ('text','tool_use'))
            if block['type'] == 'tool_use':
                require(block['name']=='Read' and not calls, 'Only one approved file read is allowed.')
                calls.append(block.get('input',{}))
            else:
                parts.append(block.get('text',''))
        if delta.get('type'):
            require(delta['type'] in ('text_delta','input_json_delta'))
        if 'text' in delta:
            parts.append(delta['text'])
        if 'partial_json' in delta:
            fragments.append(delta['partial_json'])
        if delta.get('stop_reason'):
            stops.append(delta['stop_reason'])
        ended = event.get('type') == 'message_stop'
    require(ended and len(stops)==1, 'Interrupted model response.')
    output = usage.get('output_tokens')
    require(type(output) is int and 0 <= output <= LIMIT)
    if calls:
        require(stops==['tool_use'] and not (calls[0] and fragments))
        args = json.loads(''.join(fragments)) if fragments else calls[0]
        require(type(args) is dict and set(args)=={'file_path'} and
                args['file_path'] in ('fixture.txt','./fixture.txt',str(allowed)),
                'The model requested a different file or unsupported read options.')
        return dict(file_path=str(allowed)),output
    text = ''.join(parts)
    require(not fragments and stops==['end_turn'] and text.strip() and '<think>' not in text,
            'Missing answer or output limit reached.')
    return text,output


def events(result, count, output):
    yield dict(type='message_start',message=dict(id='msg_'+secrets.token_hex(8),
               type='message',role='assistant',model='qwen4',content=[],stop_reason=None,
               stop_sequence=None,usage=dict(input_tokens=count, output_tokens=0)))
    if isinstance(result,dict):
        block = dict(type='tool_use',id='toolu_'+secrets.token_hex(8),name='Read',input={})
        delta = dict(type='input_json_delta',partial_json=json.dumps(result))
        stop = 'tool_use'
    else:
        block = dict(type='text',text='')
        delta = dict(type='text_delta',text=result)
        stop = 'end_turn'
    yield dict(type='content_block_start',index=0,content_block=block)
    yield dict(type='content_block_delta',index=0,delta=delta)
    yield dict(type='content_block_stop',index=0)
    yield dict(type='message_delta',delta=dict(stop_reason=stop,stop_sequence=None),usage=dict(output_tokens=output))
    yield dict(type='message_stop')


class Loopback:
    """No client headers, redirects, environment proxies or cloud endpoints."""
    def __init__(self):
        self.active = None
        self.closed = False

    def __call__(self, path, payload=None):
        conn = HTTPConnection('127.0.0.1',8094,timeout=300)
        self.active = conn
        try:
            require(not self.closed)
            if payload is None:
                conn.request('GET',path)
            else:
                conn.request('POST',path,json.dumps(payload),{'Content-Type':'application/json'})
            with conn.getresponse() as response:
                require(response.status==200,'The local Messages endpoint rejected the request.')
                data = response.read(MAX_BODY+1)
                require(len(data)<=MAX_BODY)
                return data.splitlines() if path == MESSAGES else json.loads(data)
        finally:
            conn.close()
            self.active = None

    def cancel(self):
        self.closed = True
        sock = getattr(self.active,'sock',None)
        if sock:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


class Broker:
    def __init__(self, model, allowed, resume):
        self.model, self.allowed = model, allowed
        self.phase = 'answer' if resume else 'read'
        self.error = None
        self.key = secrets.token_urlsafe(32)
        self.lock = threading.Lock()

    def forward(self,path,data):
        require(self.phase!='done' and data.get('model')=='qwen4')
        require([t['name'] for t in data['tools']]==['Read'])
        require(isinstance(data['messages'],list) and data['messages'])
        body = {k:data[k] for k in ('system','messages','tools') if k in data}
        body.update(model='qwen4',temperature=0,seed=1,stream=False,max_tokens=LIMIT)
        if path == MESSAGES:
            require(data.get('stream') is True)
            if self.phase=='answer':
                require(any(block.get('type')=='tool_result' and not block.get('is_error')
                            for message in body['messages'] if message.get('role')=='user'
                            for block in message.get('content',[]) if isinstance(block,dict)),
                        'Missing the approved read result. Start a new session.')
        slot, = self.model('/slots')
        require(slot['is_processing'] is False and slot['n_ctx']==CONTEXT,
                'Requires the idle 32K Jetson service.')
        count = self.model(COUNT,body)['input_tokens']
        require(type(count) is int and 0 < count <= CONTEXT - LIMIT,
                'Input too large for 32K with the reply allowance. Start fresh with less text.')
        if path == COUNT:
            return None,count,0
        result, output = visible(self.model(MESSAGES,dict(body,stream=True)),self.allowed)
        require(isinstance(result,dict)==(self.phase=='read'),
                'Expected one initial read and then a text answer.')
        self.phase = 'answer' if self.phase=='read' else 'done'
        return result,count,output


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        self.connection.settimeout(15)
        state = self.server.broker
        path = self.path.partition('?')[0]
        if (path not in (MESSAGES,COUNT) or self.headers.get('Origin') is not None or
                self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}' or
                not secrets.compare_digest(self.headers.get('Authorization','').encode(),
                                           ('Bearer '+state.key).encode())):
            return self.send_error(403)
        try:
            size = int(self.headers['Content-Length'])
            require(0<size<=MAX_BODY and not self.headers.get('Transfer-Encoding'))
            data = json.loads(self.rfile.read(size))
            # Claude Code sends unsolicited tool-free warm-ups for multiple model names.
            require(type(data) is dict and data.get('tools') and data.get('model')=='qwen4')
        except (KeyError, ValueError, TypeError, RecursionError):
            return self.send_error(400)
        with state.lock:
            if state.error:
                return self.send_error(400)
            try:
                result,count,output = state.forward(path,data)
            except Rejected as error:
                state.error = str(error)
                return self.send_error(400)
            except (HTTPException, OSError, KeyError, TypeError, ValueError, AttributeError, RecursionError):
                state.error = 'Local request failed. Check the tunnel, 32K context, read and response format.'
                return self.send_error(400)
        self.send_response(200)
        self.send_header('Content-Type','application/json' if path==COUNT else 'text/event-stream')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        if path==COUNT:
            self.wfile.write(json.dumps(dict(input_tokens=count)).encode())
        else:
            for event in events(result,count,output):
                kind = event['type']
                self.wfile.write(f'event: {kind}\ndata: {json.dumps(event)}\n\n'.encode())


class Server(ThreadingHTTPServer):
    def handle_error(self,request,client_address):
        # Keep HTTP and provider errors out of terminal transcripts.
        self.broker.error = 'Local client disconnected.'


@contextmanager
def serve(allowed,resume,model):
    with Server(('127.0.0.1',0),Handler) as api:
        state = api.broker = Broker(model,allowed,resume)
        thread = threading.Thread(target=api.serve_forever,daemon=True,args=(0.1,))
        thread.start()
        try:
            yield f'http://127.0.0.1:{api.server_port}',state
        finally:
            model.cancel()
            api.shutdown()
            thread.join()
