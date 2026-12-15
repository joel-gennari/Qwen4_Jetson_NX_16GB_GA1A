"""System test with a disposable project and synthetic, loopback-only provider."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import threading

from .project import command, put

GOAL = 'Preserve the approved board identifier on every conversion.'
RULE = 'Keep the existing station order.'
N = 40


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, value):
        data = json.dumps(value).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        assert self.path == '/slots'
        self.respond([dict(n_ctx=32768, is_processing=False)])

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        text = '\n'.join(m['content'] for m in body['messages'])
        if self.path.endswith('/input_tokens'):
            self.server.counted = body
            self.respond(dict(input_tokens=1536))
            return
        assert self.path == '/v1/chat/completions'
        assert body == self.server.counted and GOAL in text and RULE in text
        assert 'withheld-workshop' not in text
        index = len(self.server.seen)
        assert set(re.findall('unconverted-[0-9]+', text)) == {f'unconverted-{index}'}
        assert f'sealed-result-{index}!' not in text
        if index:
            assert f'sealed-result-{index-1}!' in text
        self.server.seen.append(index)
        self.respond(dict(choices=[dict(finish_reason='stop', message=dict(content=f'sealed-result-{index}!'))],
                          timings=dict(predicted_n=10, predicted_ms=500)))


def run():
    with TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1', 0), Fixture) as server:
        root = Path(tmp).resolve()/'working'
        state = root.parent/'state'
        server.seen = []
        thread = threading.Thread(target=server.serve_forever, kwargs=dict(poll_interval=0.05), daemon=True)
        thread.start()
        try:
            steps = []
            checks = []
            put(root, 'other.txt', 'withheld-workshop')
            for n in range(N):
                path = f'stations/{n}.txt'
                put(root, path, f'unconverted-{n}\n' + 'pine oak elm ash ' * 320 + '\n')
                checks.append(dict(id=f'board{n}', path=path, exact=f'sealed-result-{n}!\n'))
                steps.append(dict(id=f'phase{n}', work='Convert this record.', target=path,
                                  needs=[steps[-1]['id']] if n else [],
                                  reads=[steps[-1]['target']] if n else [], checks=[checks[-1]]))
            plan = dict(goal=GOAL, rules=[RULE], steps=steps, integration=checks,
                        max_attempts=N, max_retries=0)
            def cli(*args, data=None):
                return command(state, *args, data=data, bundle=Path.cwd())

            job = json.loads(cli('submit', '--workspace', str(root), '--allow-read', '--allow-edits', data=plan))['id']
            progress = []
            for mode in ('--once', '--once', '--drain'):
                cli('serve', '--port', str(server.server_port), mode)
                status = json.loads(cli('status', job))
                progress.append(len(status['done']))
            if (status['status'] != 'complete' or len(server.seen) != N or status['attempts'] != N
                    or len(status['done']) != N or not 0 < progress[0] < progress[1] < N
                    or any((root/c['path']).read_text() != c['exact'] for c in checks)
                    or (root/'other.txt').read_text() != 'withheld-workshop'):
                raise AssertionError('Incomplete, duplicated or unapproved changes')
            return dict(steps=N, progress=progress, calls=len(server.seen), checks=N,
                        scripted_input_per_call=1536, scripted_input_total=N*1536, unapproved_transmissions=0)
        finally:
            server.shutdown()
            thread.join()


if __name__ == '__main__':
    print(json.dumps(run(), indent=2))
