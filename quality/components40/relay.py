"""Serial loopback relay under the live Jetson client guard. No prompt or output logging."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sys
import time
import urllib.request


class Relay(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        if self.path not in ('/v1/chat/completions','/tokenize'):
            return self.send_error(404)
        size = int(self.headers['Content-Length'])
        if not 0<size<=1024*1024:
            return self.send_error(400)
        data = self.rfile.read(size)
        body = json.loads(data)
        inference = self.path!='/tokenize'
        if inference and not (body.get('stream') and body.get('cache_prompt') and
                              body.get('model')=='qwen4' and body['max_tokens']<=3072):
            return self.send_error(400)
        req = urllib.request.Request('http://127.0.0.1:8094'+self.path,data,{'Content-Type':'application/json'})
        seen = False
        start = time.monotonic()
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=360) as stream:
            self.send_response(200)
            self.send_header('Content-Type','text/event-stream' if inference else 'application/json')
            self.end_headers()
            try:
                for raw in stream:
                    self.wfile.write(raw)
                    if raw.startswith(b'data: {'):
                        event = json.loads(raw[6:])
                        seen |= any(bool(c['delta'].get('reasoning_content') or c['delta'].get('reasoning'))
                                    for c in event.get('choices',[]))
                        t = event.get('timings')
                        if t:
                            print(json.dumps(dict(budget=body.get('reasoning_budget_tokens',0),
                                  n=t['predicted_n'],prompt=t['prompt_n'],cached=t['cache_n'],
                                  seconds=round(time.monotonic()-start,2),thinking=seen)),flush=True)
            except (ConnectionResetError,BrokenPipeError):
                print('cancelled',flush=True)


if __name__=='__main__':
    root = Path(sys.argv[1])
    with HTTPServer(('127.0.0.1',18094),Relay) as server:
        server.timeout = 1
        (root/'ready').touch()
        start = time.monotonic()
        while not (root/'end').exists() and time.monotonic()-start<650:
            server.handle_request()
