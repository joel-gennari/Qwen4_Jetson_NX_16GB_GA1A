"""Loopback-only, authenticated text API for the resident ISTA slot."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
import threading
import time

from chat import request_usage
from ga1a_os import ista_harness, ista_session


MODELS = ('ista32', 'qwen4', 'qwen4-off')


def models_for(context):
    if context == 65536:
        return ('ista64', *MODELS[1:])
    if context == 32768:
        return MODELS
    raise ValueError('Unsupported ISTA context')

CHAT = '/' + request_usage.PATH
COUNT = CHAT + '/input_tokens'
MAX_BYTES = 1024 * 1024


def _message(item):
    if (not isinstance(item, dict) or item.get('role') not in ('system', 'developer', 'user', 'assistant')
            or item.get('tool_calls') or item.get('function_call')):
        raise ValueError
    text = item.get('content')
    if isinstance(text, list) and all(isinstance(p, dict) and p.get('type') == 'text'
                                      and isinstance(p.get('text'), str) for p in text):
        text = '\n'.join(p['text'] for p in text)
    if not isinstance(text, str) or not text.strip():
        raise ValueError
    text.encode('utf-8')
    return dict(role=item['role'], content=text)


def _payload(body, raw, context):
    """Render once for both counting and inference. Never forward private server controls."""
    if (not isinstance(body, dict) or body.get('model') not in models_for(context)
            or body.get('n', 1) != 1 or type(body.get('stream', False)) is not bool
            or type(body.get('ga1a_direct', False)) is not bool or not isinstance(body.get('messages'), list)
            or body.get('tools') or body.get('functions') or body.get('response_format')
            or body.get('ga1a_preview')):
        raise ValueError
    messages = [_message(item) for item in body['messages']]
    if not messages or messages[-1]['role'] != 'user':
        raise ValueError
    mode = body.get('ga1a_thinking', 'off' if body['model'] == 'qwen4-off' else 'quick')
    if mode == 'standard':
        mode = 'short'
    if body['model'] == 'qwen4-off' and mode not in ('off', 'quick'):
        raise ValueError
    if mode == 'full':  # Existing terminal clients request exactly 1,536 thinking tokens.
        budget, reply = 1536, 2560
    else:
        budget, reply = ista_session.ista_limits(context, mode)
    limit = body.get('max_completion_tokens', body.get('max_tokens', reply))
    if type(limit) is not int or limit <= budget:
        raise ValueError
    question = messages[-1]['content']
    signature = False
    if not raw and not body.get('ga1a_direct') and not question.lstrip().startswith('<task>'):
        guide = ista_harness.ista_turn if budget else ista_harness.quick_turn
        messages[-1]['content'], signature = guide(question)
    payload = dict(model='qwen4', messages=messages, temperature=0, seed=1, presence_penalty=1.5,
                   stream=True, cache_prompt=False, max_tokens=min(limit, reply), qwen4_mode='coding',
                   chat_template_kwargs=dict(enable_thinking=bool(budget)))
    if budget:
        payload['reasoning_budget_tokens'] = budget
    if body.get('stop'):
        stops = body['stop']
        if isinstance(stops, str):
            stops = [stops]
        if (not isinstance(stops, list) or len(stops) > 16
                or any(not isinstance(s, str) or not 0 < len(s) <= 512 for s in stops)):
            raise ValueError
        payload['stop'] = stops
    return payload, question != messages[-1]['content'], signature


class _Client:
    def __init__(self, model):
        self.model = model

    def request(self, path, body=None):
        with self.model.http('/'+path, body) as response:
            return json.load(response)


def _events(lines):
    """Allow only visible text, and require the upstream finish and end markers."""
    stop = None
    for line in lines:
        if not line.startswith(b'data:'):
            continue
        data = line[5:].strip()
        if data == b'[DONE]':
            if stop:
                yield '', stop
                return
            break
        event = json.loads(data)
        if 'error' in event:
            break
        if event.get('choices') == []:
            continue
        choice, = event['choices']
        text = choice['delta'].get('content')
        if stop or (text is not None and not isinstance(text, str)):
            break
        if text:
            yield text, None
        stop = choice.get('finish_reason')
        if stop not in (None, 'stop', 'length'):
            break
    raise RuntimeError('Incomplete ISTA response.')


class _Handler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *args):
        pass

    def _headers(self, code, kind='application/json', size=None):
        self.send_response(code)
        self.send_header('Content-Type', kind)
        if size is not None:
            self.send_header('Content-Length', str(size))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()

    def _json(self, result, code=200):
        data = json.dumps(result).encode()
        self._headers(code, size=len(data))
        self.wfile.write(data)

    def _error(self, status, message):
        self._json(dict(error=dict(message=message, type='ga1a_error')), status)

    def _authorized(self):
        return ('Origin' not in self.headers and len(self.headers.get_all('Authorization', [])) == 1
                and secrets.compare_digest(self.headers['Authorization'].encode(), self.server.auth))

    def do_GET(self):
        if not self._authorized():
            return self._error(401, 'API key required.')
        if self.path == '/ga1a/v1/usage':
            return self._json(dict(requests=self.server.history.recent()))
        if self.path not in ('/v1/models', '/ga1a/v1/models'):
            return self._error(404, 'Unknown route.')
        models = [dict(id=name, object='model', created=0, owned_by='local') for name in models_for(self.server.client.model.context)]
        self._json(dict(object='list', data=models))

    def do_POST(self):
        if not self._authorized():
            return self._error(401, 'API key required.')
        if self.path not in (CHAT, COUNT, '/ga1a'+CHAT, '/ga1a'+COUNT):
            return self._error(404, 'Unknown route.')
        length = self.headers.get('Content-Length', '')
        if ('Transfer-Encoding' in self.headers or len(self.headers.get_all('Content-Length', [])) != 1
                or not length.isdecimal() or len(length) > 8 or not 0 < int(length) <= MAX_BYTES):
            return self._error(413, 'Expected at most 1 MiB of JSON.')
        raw = self.rfile.read(int(length))
        model = self.server.client.model
        try:
            if len(raw) != int(length):
                raise ValueError
            body = json.loads(raw)
            payload, guided, signature = _payload(body, self.path.startswith('/v1/'), model.context)
        except (TypeError, ValueError, RecursionError, ista_session.SwitchError):
            return self._error(400, 'Expected a text conversation and a valid ISTA thinking budget.')
        turn = None
        self.streaming = False
        try:
            with self.server.acquire() as available:
                if not available:
                    return self._error(409, 'Another request is active.')
                client = self.server.client
                slot, = client.request('slots')
                if slot['n_ctx'] != model.context or slot['is_processing'] is not False:
                    return self._error(409, 'ISTA slot unavailable.')
                if self.path.endswith('/input_tokens'):
                    result = request_usage.measure_answer(payload, client, guided, slot)
                else:
                    turn = self.server.history.start(lambda: client)
                    step = turn.check('answer', payload, slot=slot)
                    if (signature and len(payload['messages']) == 1 and model.can_repair
                            and step['input_tokens'] <= 2048):
                        payload['presence_penalty'] = 0.0
                    model.last_scope = None
                    with turn.observe(step) as observe, model.http(CHAT, payload) as response:
                        result = self._reply(body, turn, _events(observe(response)))
            # Release the lease and finalize accounting before clients can submit a follow-up.
            if self.streaming:
                self.wfile.write(b'data: [DONE]\n\n')
            else:
                self._json(result)
        except request_usage.ContextOverflow as exc:
            turn.failed(exc)
            self._error(413, str(exc))
        except (BrokenPipeError, ConnectionResetError):
            if turn:
                turn.update(status='interrupted')
        except Exception as exc:
            if turn:
                turn.failed(exc)
            if self.streaming:
                self.wfile.write(b'data: {"error":{"message":"Incomplete ISTA reply."}}\n\n')
            else:
                self._error(504 if isinstance(exc, TimeoutError) else 502, 'ISTA unavailable.')

    def _reply(self, body, turn, events):
        common = dict(id=turn.row['id'], created=int(time.time()), model=body['model'])

        def send(delta, stop=None):
            chunk = dict(common, object='chat.completion.chunk',
                         choices=[dict(index=0, delta=delta, finish_reason=stop)])
            self.wfile.write(b'data: '+json.dumps(chunk).encode()+b'\n\n')

        self.streaming = body.get('stream', False)
        if self.streaming:
            self._headers(200, 'text/event-stream')
            send(dict(role='assistant'))
        parts = []
        for part, stop in events:
            if self.streaming:
                send(dict(content=part) if part else {}, stop)
            else:
                parts.append(part)
        turn.finish(stop, '')
        if not self.streaming:
            message = dict(role='assistant', content=''.join(parts))
            return dict(common, object='chat.completion',
                        choices=[dict(index=0, message=message, finish_reason=stop)])


@contextmanager
def gateway(model, key, acquire):
    """Share the workstation's exclusive slot lease. Never expose the engine key."""
    if model.context not in (32768, 65536) or not isinstance(key, str) or not key.strip():
        raise ValueError('Expected ISTA 32K or 64K and a gateway key.')
    with ThreadingHTTPServer(('127.0.0.1', 0), _Handler) as server:
        server.auth = ('Bearer '+key).encode()
        server.client = _Client(model)
        server.history = request_usage.History()
        server.acquire = acquire
        thread = threading.Thread(target=server.serve_forever, args=(0.1,), daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()
