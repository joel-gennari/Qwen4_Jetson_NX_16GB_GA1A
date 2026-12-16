"""Debounced, volatile terminal previews. Only Enter commits a turn."""
from http.client import HTTPConnection, HTTPException
import json
import re
import socket
import threading
import time

from ga1a_os.running_sum import RunningSum
from ga1a_os.terminal import THINKING, request_body


IDEAS = (
    'Write a six-word mystery set on Mars.',
    'Make a tiny HTML sunset with a boat. Use one file.',
    'Give me a riddle about an everyday object. Let me guess.',
    'Show me a three-line Python trick and explain it in one sentence.',
    'Invent a weekend project for a Jetson and a camera.',
    'You run a moon café. Give me three specials and their prices.',
)


def hint(text):
    words = text.split()
    if not words:
        return 'Type a request. A pause starts a private check on this Jetson.'
    plain = ' '.join(words)
    action = re.match(r"(?:(?:please|can you|could you|i want (?:you )?to|i need (?:you )?to) )?"
                      r"(fix|debug|compare|create|write|make|add|explain|build|find|change|remove|test|check) (.+)",
                      plain, re.I)
    if action:
        return f'Possible task   {action[1].capitalize()} {action[2][:180]}'
    first = words[0].lower()
    if first in ('what','why','how','where','when','which','who','can','could','is','are') or text.endswith('?'):
        return 'Reading your question…'
    return 'Waiting for a pause to start the reply…'


class Busy(Exception):
    pass


class Preview:
    def __init__(self, runtime, history, delay=.32, *, direct=False, thinking='off'):
        if thinking not in THINKING:
            raise ValueError('Invalid thinking mode')
        self.default_thinking = self.thinking = thinking
        self.direct = direct
        self.addition = RunningSum()
        self.runtime = runtime
        self.history = list(history)
        self.delay = delay
        self.lock = threading.Condition()
        self.text = ''
        self.editing = False
        self.status = 'Live on Jetson'
        self.idea = len(history) // 2 % len(IDEAS)
        self.pending = bool(history and history[-1]['content'].startswith('GA1A decision '))
        self.lines = self.idle_lines()
        self.revision = 0
        self.due = self.peer = self.ticket = None
        self.closed = self.running = False
        self.worker = threading.Thread(target=self.run, daemon=True)
        self.started = time.monotonic()
        self.worker.start()

    def idle_lines(self):
        if self.pending:
            return ['Review the proposed rule before sending.']
        if not self.direct:
            return [hint('')]
        return ['Try   ' + IDEAS[self.idea], 'Ctrl-G   Load an idea or cycle to the next one']

    def next_idea(self):
        if self.pending or not self.direct:
            return None
        text = IDEAS[self.idea]
        self.idea = (self.idea + 1) % len(IDEAS)
        return text

    def snapshot(self):
        with self.lock:
            state = self.status
            lines = list(self.lines)
            if self.running and (not self.ticket or self.status == 'Thinking'):
                elapsed = time.monotonic() - self.started
                state += f' · {elapsed:.1f}s'
                if self.status == 'Thinking':
                    # A running indicator, independent of the private token stream.
                    dot = (0, 1, 2, 3, 2, 1)[int(elapsed * 5) % 6]
                    lines = [' '.join('●' if i == dot else '·' for i in range(4)),
                             'Enter to continue with this reply.']
            if self.thinking != self.default_thinking:
                state = f'{self.thinking.title()} this turn · {state}'
            elif self.thinking != 'off':
                state = f'{self.thinking.title()} · {state}'
            return state, lines

    def reset(self):
        self.revision += 1
        self.due = self.ticket = None
        self.running = False
        if self.peer is not None:
            try:
                self.peer.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.peer = None
        self.lock.notify_all()

    def cycle_thinking(self):
        with self.lock:
            if self.closed or self.pending:
                return
            self.thinking = THINKING[(THINKING.index(self.thinking)+1) % len(THINKING)]
            # Force a new revision even when the text hasn't changed.
            self.update(self.text, switched=True)

    def update(self, text, *, switched=False):
        boundary = text.endswith((' ', '\n'))
        text = text.strip()
        with self.lock:
            if (self.direct and self.thinking == 'off' and boundary and self.text == text and self.due is not None
                    and not text.endswith(('.', '?', '!'))):
                # A space is still typing. Avoid launching a request for each
                # word and blocking the final sentence on a cancelled prefill.
                self.due = time.monotonic() + min(self.delay, .18)
                self.lock.notify_all()
            if self.closed or (not switched and self.text == text):
                return
            self.reset()
            # Skip the extra checkpoint on a one-shot paste or replacement.
            self.editing = len(self.text) >= 16 and self.text[:16] == text[:16]
            self.text = text
            self.status = 'Live on Jetson'
            self.lines = self.idle_lines() if not text else [hint(text) if not self.direct else '']
            if not text or text.startswith('/') or len(text) > 4096:
                self.addition.clear()
            if text.startswith('/'):
                self.status, self.lines = 'Command', ['Press Enter to apply.']
            elif self.pending:
                self.status, self.lines = 'Decision pending', ['Review the proposed rule before sending.']
            elif len(text) > 4096:
                self.status, self.lines = 'Long message', ['The full request will be checked on Enter.']
            elif self.direct and (result := self.addition.update(text)):
                self.status, self.lines = result
            elif len(text) >= 2:
                delay = self.delay
                if switched:
                    delay = 0
                elif self.direct and self.thinking == 'off':
                    # Start on sentence endings, leaving a short window for
                    # bursts of buffered input. Other edits wait for a pause.
                    delay = min(delay, .012 if text[-1] in '.?!' else .18)
                self.due = time.monotonic() + delay

    def cancel(self):
        with self.lock:
            self.reset()
            self.addition.clear()
            self.status, self.lines = 'Cancelled', ['Enter sends normally. Edit to start a new check.']

    def close(self):
        with self.lock:
            self.closed = True
            self.reset()
            self.addition.clear()

    def local_answer(self, text):
        # Strictly the current, complete expression. Never consume an earlier
        # result after cancellation, an edit or when a decision is pending.
        with self.lock:
            if not self.closed and self.direct and text == self.text:
                return self.addition.answer
        return None

    def submit(self, text):
        with self.lock:
            if (text != self.text or not text or text.startswith('/') or not (self.running or self.ticket)
                    or self.status == 'Waiting for the model'):
                self.reset()
                return None
            # Once submitted, finish this exact in-flight check instead of restarting it.
            if self.running and not self.ticket:
                print('  Starting reply…' if self.direct else '  Finishing the live task check…', flush=True)
                self.lock.wait_for(lambda: self.ticket or not self.running, timeout=20)
            return self.ticket

    def run(self):
        while True:
            with self.lock:
                while not self.closed:
                    if self.due is None:
                        self.lock.wait()
                    elif self.due > time.monotonic():
                        self.lock.wait(self.due-time.monotonic())
                    else:
                        break
                if self.closed:
                    return
                revision, text = self.revision, self.text
                self.due, self.running = None, True
                self.started = time.monotonic()
                if self.direct:
                    self.status, self.lines = 'Starting reply', []
            try:
                # The previous cancelled request may still be releasing the single
                # model slot. Retry only a busy response, never an answer.
                for delay in (.045, .09, .18, .3, .6, 1, 1.5, 0):
                    try:
                        self.fetch(revision, text)
                        break
                    except Busy:
                        with self.lock:
                            if self.revision != revision:
                                break
                            self.status = 'Waiting for the model'
                            self.lines = ['The current request has priority.']
                            if self.lock.wait_for(lambda: self.revision != revision, delay):
                                break
            except (ValueError, KeyError, OSError, HTTPException, TypeError):
                pass
            finally:
                with self.lock:
                    if revision == self.revision:
                        self.running = False
                        self.peer = None
                        if not self.ticket:
                            self.status = 'Preview unavailable'
                            self.lines = ['The model could not finish the preview. Enter sends normally.']
                        else:
                            self.status = 'Preview expired'
                            self.ticket = None
                            self.lines = [hint(self.text)]
                        self.lock.notify_all()

    def fetch(self, revision, text):
        info = self.runtime.session(self.runtime.STATE)
        if info['model_port'] != 8094:
            return
        with self.lock:
            if self.closed or revision != self.revision:
                return
            request = request_body(self.history, text, self.direct, self.thinking)
        body = json.dumps(request)
        if len(body) > 65536:
            return
        conn = HTTPConnection('127.0.0.1', info['editor_port'], timeout=110)
        try:
            conn.connect()
            headers = {'Authorization':'Bearer '+info['api_key'], 'Content-Type':'application/json'}
            with self.lock:
                if self.revision != revision:
                    return
                self.peer = conn.sock
                if self.direct and self.editing:
                    headers['X-GA1A-Editing'] = '1'
            conn.request('POST','/ga1a/v1/preview', body, headers)
            with conn.getresponse() as response:
                if response.status == 409:
                    raise Busy
                if response.status != 200:
                    return
                reply = ''
                for line in response:
                    event = json.loads(line)
                    if event.get('busy'):
                        raise Busy
                    with self.lock:
                        if revision != self.revision:
                            return
                        if 'state' in event:
                            self.status = event['state']
                            if self.status == 'Thinking':
                                self.started = time.monotonic()
                            if 'rows' in event:
                                self.lines = event['rows']
                        elif 'part' in event:
                            reply += event['part']
                            self.lines = [reply]
                            self.status = 'Writing reply'
                        elif event.get('complete'):
                            self.status = 'Reply ready'
                        elif re.fullmatch('[0-9a-f]{48}', event.get('ticket','')):
                            if event.get('direct'):
                                self.lines = []
                                self.status = 'Starting reply'
                            elif event['ask']:
                                self.lines = [event['task'], event['plan'], event['ask']]
                                if event.get('assumption'):
                                    self.lines.append('Proposed rule — '+event['assumption'])
                                self.status = 'Question ready'
                            else:
                                self.lines = [event['task'], event['plan']]
                                self.status = 'Starting reply'
                            self.ticket = event['ticket']
                            self.lock.notify_all()
        finally:
            conn.close()
