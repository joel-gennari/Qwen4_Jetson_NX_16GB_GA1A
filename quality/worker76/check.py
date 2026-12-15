"""Cross-process acceptance test for two optional worker checks on a temporary checkout."""
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from quality.worker68live.scale import Fixture

PYTHON = 'def packet(size): return {"size": size}'
PACKET = '{"size": 17}'
RESPONSES = (PYTHON.replace(': size}', ': siez}'), PYTHON, '{"size":"17"}', PACKET)


class Script(Fixture):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path.endswith('/input_tokens'):
            self.server.counted = body
            self.respond(dict(input_tokens=500))
            return
        assert self.path == '/v1/chat/completions' and body == self.server.counted
        task = json.loads(body['messages'][-1]['content'])
        assert not task.keys() & {'schemas', 'checks', 'integration'}
        text = RESPONSES[len(self.server.seen)]
        self.server.seen.append(task)
        self.respond(dict(choices=[dict(finish_reason='stop', message=dict(content=text))]))


def plan():
    syntax = dict(id='code', path='packet.py', python_syntax=True)
    shape = dict(id='shape', path='packet.json', schema_id='packet')
    schema = dict(type='object', properties=dict(size=dict(type='integer', minimum=1)),
                  required=['size'], additionalProperties=False)
    return dict(goal='Produce a packet containing a positive integer size.', rules=[],
                schemas={'packet': schema},
                steps=[dict(id='encoder', target='packet.py', needs=[], reads=[],
                            work='Return an object with a size field.', ruff_names=True,
                            checks=[syntax]),
                       dict(id='sample', target='packet.json', needs=['encoder'], reads=['packet.py'],
                            work='Provide an example packet of size 17.', checks=[shape])],
                integration=[syntax, shape])


def check(ruff):
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1', 0), Script) as server:
        root = Path(tmp).resolve()
        project = root/'project'
        project.mkdir()
        source, data = project/'packet.py', project/'packet.json'
        source.write_text('def packet(size): return size\n')
        data.write_text('{}\n')
        server.seen = []
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()

        def cli(*args, request=None):
            cmd = [sys.executable, '-B', '-m', 'ga1a_worker', '--state', root/'queue', *args]
            result = subprocess.run(cmd, input=json.dumps(request), capture_output=True,
                                    check=True, timeout=12, text=True)
            return json.loads(result.stdout) if result.stdout else None

        try:
            key = cli('submit', '--workspace', project, '--allow-read', request=plan())['id']
            for path, expected in [(source, PYTHON), (data, PACKET)]:
                before = path.read_bytes()
                cli('serve', '--drain', '--port', str(server.server_port), '--ruff', ruff)
                status = cli('status', key)
                assert status['status'] == 'waiting_approval' and path.read_bytes() == before
                diff = cli('diff', key)
                assert diff['digest'] == status['digest'] and expected in diff['diff']
                cli('approve', key, status['digest'])
                cli('serve', '--once', '--port', str(server.server_port), '--ruff', ruff)
                assert path.read_text() == expected+'\n'
            final = cli('status', key)
            assert final['status'] == 'complete' and final['attempts'] == 4
            assert [t['target'] for t in server.seen] == ['packet.py']*2 + ['packet.json']*2
            assert server.seen[1]['previous_candidate_diagnostics'][0]['rule'] == 'F821'
            assert server.seen[3]['files']['packet.py'] == PYTHON+'\n'
            assert server.seen[3]["last_failed_checks"] == ["shape"]
            assert server.seen[3]["previous_candidate_diagnostics"] == [
                dict(rule="shape", path="/size", keyword="type")]
            assert json.loads(data.read_text()) == {'size': 17}
            print('Two verified edits, four attempts, two explicit approvals.')
        finally:
            server.shutdown()
            thread.join()


if __name__ == '__main__':
    check(sys.argv[1])
