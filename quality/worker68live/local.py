"""Check the live fixture using fixed responses, without a model or network listener beyond loopback."""
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import threading

from . import project, scale


class Script(scale.Fixture):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path.endswith('/input_tokens'):
            self.server.counted = body
            self.respond(dict(input_tokens=220))
            return
        assert self.path == '/v1/chat/completions' and body == self.server.counted
        assert body['max_tokens'] == 1024 and body['reasoning_budget_tokens'] == 256
        task = json.loads(body['messages'][-1]['content'])
        assert 'checks' not in task and 'integration' not in task and 'exact' not in task
        self.server.steps.append(task['target'])
        assert 'caller.txt' not in task['files'] or task['target'] == 'config.json'
        if task['target'] == 'export.json':
            assert json.loads(task['files']['config.json'])['capacity'] == 24
        text = {
            'config.json': '{"region":"north","capacity":24,"tag":"004"}',
            'export.json': '{"remaining":17,"region":"north"}',
            'display.py': 'def render(tag):\n    return str(tag)',
        }[task['target']]
        self.respond(dict(choices=[dict(finish_reason='stop', message=dict(content=text))],
                          timings=dict(predicted_n=40, predicted_ms=1400)))


def check():
    with ThreadingHTTPServer(('127.0.0.1', 0), Script) as server:
        server.steps = []
        thread = threading.Thread(target=server.serve_forever, kwargs=dict(poll_interval=0.05), daemon=True)
        thread.start()
        try:
            result = project.run(bundle=Path.cwd(), port=server.server_port)
            if not (result['complete'] and result['attempts'] == 3 and result['after_first'] == 1
                    and server.steps == ['config.json', 'export.json', 'display.py']):
                raise AssertionError('Wrong completion or launch order')
        finally:
            server.shutdown()
            thread.join()


if __name__ == '__main__':
    check()
    print('Scripted three-file acceptance check passed.')
