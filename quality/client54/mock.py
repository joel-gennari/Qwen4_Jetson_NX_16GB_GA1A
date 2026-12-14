"""Real Cline CLI, scripted model, no device. Test a file read and a resumed task."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

from quality.client54 import cline
from quality.client54.tasks import PROBE


def completion(response, text):
    response.send_response(200)
    response.send_header('Content-Type','text/event-stream')
    response.end_headers()
    for delta, reason in [(dict(role='assistant',content=text),None),({},'stop')]:
        chunk = dict(id='chatcmpl-local',model='qwen4-off',object='chat.completion.chunk',
                     choices=[dict(index=0,delta=delta,finish_reason=reason)])
        response.wfile.write(('data: '+json.dumps(chunk)+'\n\n').encode())
    response.wfile.write(b'data: [DONE]\n\n')


class Script(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        messages = json.dumps(body['messages'])
        found = PROBE.expected in messages
        resume = PROBE.followup in messages
        self.server.calls.append((found,resume))
        if self.headers.get('Authorization') != 'Bearer mock-local-only' or self.path!='/v1/chat/completions':
            return self.send_error(400)
        if len(self.server.calls)>3:
            return self.send_error(400)
        if len(self.server.calls)==1:
            answer = '<read_file><path>fixture.txt</path></read_file>'
        else:
            value = PROBE.second if resume else PROBE.expected
            answer = f'<attempt_completion><result>{value}</result></attempt_completion>'
            if self.server.incomplete and not resume:
                # Handwritten reproduction only. The strict broker rejects this form.
                answer = (f'<attempt_completion>\n<result>{value}</result>\n'
                          '<task_progress>\n- [x] Read fixture.txt\n</task_progress>')
        completion(self,answer)


def check(incomplete=False):
    with ThreadingHTTPServer(('127.0.0.1',0),Script) as model:
        model.calls = []
        model.incomplete = incomplete
        threading.Thread(target=model.serve_forever,daemon=True).start()
        try:
            result = cline.run(f'http://127.0.0.1:{model.server_port}',PROBE.question,
                               PROBE.followup,PROBE.fixture,timeout=22)
        finally:
            model.shutdown()
        print('Call states (read, resume)',model.calls)
        if (model.calls != [(False,False),(True,False),(True,True)] or
            result['first']!=PROBE.expected or result['resumed']!=PROBE.second):
            raise RuntimeError('Synthetic Cline test failed')
        print('Cline file read and resume passed')


if __name__ == '__main__':
    check()
    check(incomplete=True)
