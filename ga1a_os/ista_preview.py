"""One cancellable, in-memory ISTA chat draft for the workstation SSH peer."""
from contextlib import closing
import json
from queue import Queue, Empty
import socket
from threading import Event, Thread
import time

if __name__ != '__main__':
    from ga1a_os.ista_session import SwitchError, thinking_label


class IstaPreview:
    """Only the peer thread writes frames or commits history. Never store reasoning."""

    def __init__(self, model, history, data):
        self.model = model
        self.history = [dict(turn) for turn in history]
        self.data = list(data)
        text, _, self.mode = data[:3]
        self.due = time.monotonic() + (.32 if self.mode not in ('off', 'quick') else
                                      .025 if text.rstrip().endswith(('.', '?', '!')) else .18)
        self.cancelled = Event()
        self.chunks = Queue()
        self.worker = self.connection = None
        self.answer = ''
        self.done = False
        self.error = None

    def attach(self, sock):
        self.connection = sock
        if self.cancelled.is_set():
            raise InterruptedError

    def close(self):
        if self.worker is None:
            return
        self.cancelled.set()
        sock = self.connection
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self.worker.join()

    def generate(self):
        text = self.data[0]
        repair = 'auto' if self.data[4:] == ['signature'] else None
        body = dict(messages=[*self.history, dict(role='user', content=text)], ga1a_thinking=self.mode)
        finish = None
        try:
            with closing(self.model.transport(None, '/chat/completions', body, scope='chat',
                                              repair=repair, preview=self)) as stream:
                for line in stream:
                    if self.cancelled.is_set():
                        return
                    if not line.startswith(b'data:'):
                        continue
                    payload = line[5:].strip()
                    if payload == b'[DONE]':
                        if finish == 'stop':
                            self.chunks.put(None)
                            return
                        break
                    event = json.loads(payload)
                    if 'error' in event:
                        break
                    if event.get('choices') == []:
                        continue
                    choice, = event['choices']
                    fragment = choice['delta'].get('content')
                    if fragment:
                        self.chunks.put(self.model.terminal.visible(fragment))
                    finish = choice.get('finish_reason') or finish
        except SwitchError as exc:
            self.chunks.put(exc)
            return
        except Exception:
            pass
        self.chunks.put(SwitchError('Incomplete ISTA reply. This turn was left out of the conversation.'))

    def collect(self, *, submit=False):
        while not self.done:
            try:
                chunk = self.chunks.get(block=submit)
            except Empty:
                return
            if chunk is None or isinstance(chunk, Exception):
                self.done = True
                self.error = chunk
            else:
                self.answer += chunk
                if submit:
                    print(chunk, end='', flush=True)

    def snapshot(self):
        label = thinking_label(self.mode) + ' · '
        if self.worker is None:
            if time.monotonic() < self.due:
                return label+'Live on Jetson', ['']
            self.worker = Thread(target=self.generate, daemon=True)
            self.worker.start()
        self.collect()
        if self.error or (self.done and not self.answer.strip()):
            return label+'Preview stopped', ['Press Enter to send normally.']
        if self.answer:
            return label+('Reply ready' if self.done else 'Writing'), self.answer.splitlines()
        return label+('Starting' if self.mode in ('off', 'quick') else 'Thinking'), ['Enter to continue with this reply.']

    def submit(self, history, data):
        if (self.worker is None or self.error or self.cancelled.is_set()
                or history != self.history or data != self.data):
            return False
        print(f'  ISTA · {thinking_label(self.mode)}  '+self.answer, end='', flush=True)
        self.collect(submit=True)
        print()
        if self.error:
            raise self.error
        if not self.answer.strip():
            raise SwitchError('Empty ISTA reply. This turn was left out of the conversation.')
        self.model.last_scope = self.model.pending_scope
        history.extend([dict(role='user', content=data[0]), dict(role='assistant', content=self.answer)])
        return True
