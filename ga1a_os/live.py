"""A cancellable, text-only answer preview for the owner's local terminal."""
from contextlib import contextmanager
import json
import queue
import re
import secrets
import select
import threading
import time


def terminal_model(body):
    if 'ga1a_thinking' in body:
        return body.get('model') == 'qwen4' and body['ga1a_thinking'] in ('short', 'full')
    return body.get('model') == 'qwen4-off'


class Draft:
    """The foreground consumer can take over a running text-only generation."""
    def __init__(self, key, job, result, step, peer):
        self.key, self.job, self.result, self.step, self.peer = key, job, result, step, peer
        self.ticket = secrets.token_hex(24)
        self.claimed = threading.Event()
        self.output = queue.Queue()
        self.answer_key = None
        self.expiry = time.monotonic()+180

    def stream(self, turn):
        while True:
            item = self.output.get(timeout=120)
            if item is None:
                raise RuntimeError('Preview interrupted')
            if isinstance(item, dict):
                if turn:
                    turn._append(dict(item, reused=True))
                yield '', 'stop'
                return
            yield item, None


class Live:
    """One exact, single-use preview, valid only while its socket stays open."""
    def __init__(self, editor, engine):
        self.editor, self.engine = editor, engine
        self.lock = threading.Lock()
        self.ready = None

    @staticmethod
    def direct(body):
        # This is a terminal-only choice. Never skip the normal planner for
        # commands, tool clients, system prompts or the regular API format.
        return (body.get('ga1a_direct') is True and terminal_model(body)
                and body.get('stream') is True
                and not set(body) - {'model', 'messages', 'stream', 'ga1a_preview', 'ga1a_direct', 'ga1a_thinking'}
                and all(set(m) == {'role', 'content'} and m['role'] in ('user', 'assistant')
                        and isinstance(m['content'], str)
                        and (m['role'] != 'user' or not m['content'].lstrip().startswith(('/', '<task>')))
                        for m in body['messages']))

    def key(self, body):
        return self.editor.fingerprint((self.direct(body), self.editor.payload(body)))

    def take(self, ticket, digest):
        with self.lock:
            draft = self.ready
            if not draft or not isinstance(ticket, str) or ticket != draft.ticket:
                return None
            if (draft.key != digest or time.monotonic() >= draft.expiry
                    or disconnected(draft.peer) or draft.job.cancelled()):
                return None
            self.ready = None
            draft.claimed.set()
            # Transfer ownership before the foreground gate cancels other work.
            self.engine.gate.release_project(draft.job)
            return draft

    def handle(self, handler):
        try:
            size = int(handler.headers.get('Content-Length', '0'))
            if not 0 < size <= 65536:
                return handler.error(413, 'Invalid preview size.')
            body = json.loads(handler.rfile.read(size))
            if (not isinstance(body, dict) or not terminal_model(body)
                    or set(body) - {'model','messages','stream','ga1a_direct','ga1a_thinking'}):
                raise ValueError
            messages = body['messages']
            if not isinstance(messages, list) or not messages or any(
                    not isinstance(m, dict) or set(m) != {'role','content'}
                    or m['role'] not in ('user','assistant') or not isinstance(m['content'], str)
                    or (m['role'] == 'user' and m['content'].lstrip().startswith(('<task>', '/')))
                    for m in messages):
                raise ValueError
            if len(messages[-1]['content']) > 4096:
                raise ValueError
            request = self.editor.payload(body)
            key = self.key(body)
            direct = self.direct(body)
            if 'ga1a_direct' in body and not direct:
                raise ValueError
        except (ValueError, KeyError, TypeError, RecursionError):
            return handler.error(400, 'Use a regular terminal message.')
        engine = self.engine
        if engine.pending or engine.busy.locked():
            return handler.error(409, 'Foreground request pending.')
        job = engine.gate.try_project(0)
        if job is None:
            return handler.error(409, 'Model in use.')
        peer = handler.connection

        def send(**data):
            handler.wfile.write(json.dumps(data).encode() + b'\n')
            handler.wfile.flush()

        draft = None
        try:
            handler.headers_for(200, 'application/x-ndjson')
            job.deadline = time.monotonic()+20
            slot, = job.request('slots')
            if slot['is_processing']:
                send(busy=True)
                return
            if direct:
                result = step = None
                plan = None
            else:
                result, step = self.check(job, messages, peer, send, slot)
                plan, _ = result
            job.check()
            draft = Draft(key, job, result, step, peer)
            job.deadline = draft.expiry
            if direct or not plan['ask']:
                answer = self.editor.guided(request, False, direct=direct)
                draft.answer_key = self.editor.fingerprint(answer)
            with self.lock:
                self.ready = draft
            if direct:
                send(ticket=draft.ticket, direct=True)
            else:
                send(ticket=draft.ticket, task=plan['task'], plan=plan['plan'],
                     ask=plan['ask'], assumption=plan.get('assumption',''))
            if direct or not plan['ask']:
                self.generate(draft, answer, send, slot if direct else None,
                              editing=direct and handler.headers.get('X-GA1A-Editing') == '1')
            engine.gate.release_project(job)
            while not job.cancelled() and not draft.claimed.is_set() and not disconnected(peer, .15):
                with self.lock:
                    if self.ready is not draft:
                        break
        except Exception:
            if draft:
                draft.output.put(None)
        finally:
            engine.gate.release_project(job)
            with self.lock:
                if self.ready is draft:
                    self.ready = None

    def generate(self, draft, body, send, slot, *, editing=False):
        from request_usage import Turn, PATH
        job = draft.job
        turn = Turn(threading.Lock(), lambda: job)
        step = turn.check('answer', body, job, slot)
        with turn.observe(step, job.cancelled) as monitor:
            def read(stream):
                finish, visible = None, False
                confirmed = not body['chat_template_kwargs']['enable_thinking']
                for raw in monitor(stream):
                    if not draft.claimed.is_set() and disconnected(draft.peer):
                        job.stop()
                    job.check()
                    if raw.strip() == b'data: [DONE]':
                        break
                    if not raw.startswith(b'data: '):
                        continue
                    event = json.loads(raw[6:])
                    if event.get('error'):
                        raise ValueError
                    for choice in event.get('choices', []):
                        delta = choice.get('delta', {})
                        if delta.get('tool_calls') or delta.get('function_call'):
                            raise ValueError
                        # Match the editor's reasoning check. Forward only the
                        # state transition and visible answer, never private text.
                        if not confirmed and (delta.get('reasoning') or delta.get('reasoning_content')):
                            confirmed = True
                            if not draft.claimed.is_set():
                                send(state='Thinking', rows=[])
                        text = delta.get('content')
                        if text:
                            if not confirmed:
                                raise ValueError('Thinking unconfirmed')
                            visible |= bool(text.strip())
                            draft.output.put(text)
                            if not draft.claimed.is_set():
                                send(part=text)
                        finish = choice.get('finish_reason') or finish
                if finish != 'stop' or not visible:
                    raise ValueError
            # Scheduling hint only. The prompt, ticket and submission stay identical.
            job.request(PATH, dict(body, ga1a_live=True) if editing else body, read)
        draft.output.put(step)
        if not draft.claimed.is_set():
            send(complete=True)

    def check(self, job, messages, peer, send, slot):
        # Use the same parser, rendered token budget and planner as a submitted
        # request. Never call Editor.handle, register decisions or run tools here.
        from request_usage import Turn, PATH
        turn = Turn(threading.Lock(), lambda: job)
        send(state='Checking task')

        @contextmanager
        def post(path, payload):
            if path != PATH:
                raise ValueError
            step = turn.check('planner', payload, job, slot)
            with turn.observe(step, job.cancelled) as monitor:
                def read(stream):
                    # Retain only public response fields and a reasoning-present bit.
                    parts, observed, stop = [], False, None
                    last_update = 0
                    for raw in monitor(stream):
                        if disconnected(peer):
                            job.stop()
                        job.check()
                        if raw.strip() == b'data: [DONE]':
                            break
                        if not raw.startswith(b'data: '):
                            continue
                        event = json.loads(raw[6:])
                        if 'error' in event:
                            raise ValueError
                        for choice in event.get('choices', []):
                            delta = choice.get('delta', {})
                            observed |= bool(delta.get('reasoning') or delta.get('reasoning_content'))
                            fragment = delta.get('content')
                            if fragment:
                                parts.append(fragment)
                                # Only public, labelled task-check output. Never
                                # send the transport's separate reasoning fields.
                                if observed and time.monotonic() - last_update > .09:
                                    rows = []
                                    for line in ''.join(parts).splitlines():
                                        match = re.fullmatch(r'(Task|Plan):\s+([^<>]+)',line.strip())
                                        if match:
                                            rows.append(match[1]+'   '+match[2].split('| Shared:')[0][:600])
                                    if rows:
                                        send(state='Interpreting request', rows=rows[:2])
                                        last_update = time.monotonic()
                            stop = choice.get('finish_reason') or stop
                    delta = dict(content=''.join(parts), reasoning=observed)
                    return [b'data: '+json.dumps(dict(choices=[dict(delta=delta,finish_reason=stop)])).encode()]
                yield job.request(path, payload, read)

        result = self.editor.shared_work.inspect(messages, post, messages[-1]['content'])
        return result, turn.row['steps'][-1]


def disconnected(peer, timeout=0):
    try:
        return bool(select.select([peer], [], [], timeout)[0])
    except (OSError, ValueError):
        return True
