"""Single cancellable Short inference stream. Never execute a reply or retain reasoning."""
from http.client import HTTPConnection
import json
import socket
import threading
import time


class Stopped(Exception):
    pass


class Request:
    def __init__(self,port,timeout=600):
        self.port = port
        self.turn = None
        self.lock = threading.Lock()
        self.signal = threading.Event()
        self.socket = None
        self.deadline = time.monotonic()+timeout

    def cancelled(self):
        return self.signal.is_set() or time.monotonic()>=self.deadline

    def stop(self):
        self.signal.set()
        with self.lock:
            if self.socket:
                try:
                    self.socket.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def check(self):
        if self.cancelled():
            raise Stopped()

    def request(self,path,data=None,read=None):
        self.check()
        conn = HTTPConnection('127.0.0.1',self.port,timeout=max(.1,min(120,self.deadline-time.monotonic())))
        try:
            conn.connect()
            with self.lock:
                self.check()
                self.socket = conn.sock
            if data is None:
                conn.request('GET','/'+path)
            else:
                conn.request('POST','/'+path,json.dumps(data),{'Content-Type':'application/json'})
            with conn.getresponse() as response:
                if response.status!=200:
                    raise RuntimeError('Review server unavailable.')
                return (read or json.load)(response)
        finally:
            with self.lock:
                self.socket = None
            conn.close()

    def infer(self,prompt):
        slot, = self.request('slots')
        if slot['is_processing']:
            if self.turn:
                self.turn.skipped('review', 'busy', slot)
            raise Stopped()
        limit = 2560
        body = dict(model='qwen4',messages=[dict(role='user',content=prompt)],
                    temperature=0,seed=1,presence_penalty=1.5,stream=True,cache_prompt=True,
                    chat_template_kwargs={'enable_thinking':True},reasoning_budget_tokens=512,
                    max_tokens=limit)
        if self.turn:
            return self.turn.infer('review', self, slot, body)
        size = len(self.request('tokenize',dict(content=prompt,add_special=False))['tokens'])
        if size+192+limit>slot['n_ctx']:
            raise ValueError('Review needs more context.')
        return self.request('v1/chat/completions',body,self.read)

    def read(self,stream):
        parts,finish,thought = [],None,False
        for raw in stream:
            self.check()
            if raw.strip()==b'data: [DONE]':
                break
            if not raw.startswith(b'data: '):
                continue
            event = json.loads(raw[6:])
            if event.get('error'):
                raise RuntimeError('Review failed.')
            for item in event.get('choices',[]):
                delta = item.get('delta',{})
                thought |= bool(delta.get('reasoning_content') or delta.get('reasoning'))
                parts.append(delta.get('content') or '')
                finish = item.get('finish_reason') or finish
        self.check()
        if not thought or finish!='stop' or not ''.join(parts).strip():
            raise RuntimeError('Incomplete Short review.')
        return ''.join(parts)
