from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import unittest

from quality.projects69 import client
from quality.projects69.bundle import package
from quality.worker68live.scale import Fixture


class Script(Fixture):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path.endswith('/input_tokens'):
            self.server.counted = body
            self.respond(dict(input_tokens=250))
            return
        assert self.path == '/v1/chat/completions' and self.server.counted == body
        assert body['max_tokens'] == 1024 and body['reasoning_budget_tokens'] == 256
        task = json.loads(body['messages'][-1]['content'])
        key = Path(task['target']).stem
        _, brief, rows, _, _ = client.PROJECTS[self.server.project]
        _, old, expected, reads, work = next(row for row in rows if row[0] == key)
        assert task['step'] == work
        assert set(task) <= {'goal', 'rules', 'step', 'verified_dependencies', 'target', 'files',
                             'retry', 'last_failed_checks'}
        assert set(task['files']) == set(map(client.path, [key, *reads]))
        assert json.loads(task['files'][task['target']]) == old
        for item in reads:
            text = task['files'][client.path(item)]
            if item == 'brief':
                assert text == brief
            else:
                assert json.loads(text) == self.server.written[item]
        answer = expected
        if not self.server.calls and self.server.mode == 'retry':
            answer = dict(incorrect='stale')
        if self.server.mode == 'weak' and key == rows[-1][0]:
            answer = {field: 0 for field in expected}
        self.server.calls.append(key)
        self.server.written[key] = answer
        self.respond(dict(choices=[dict(finish_reason='stop', message=dict(content=json.dumps(answer)))],
                          timings=dict(predicted_n=42, predicted_ms=1000)))


class Projects(unittest.TestCase):
    def test_controls(self):
        for name, (_, _, rows, _, _) in client.PROJECTS.items():
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                client.create(root, name)
                self.assertFalse(client.score(root, name)['independent_pass'])
                for changed in [None] + [row[0] for row in rows]:
                    with self.subTest(project=name, stale=changed):
                        for key, old, new, *_ in rows:
                            (root/client.path(key)).write_text(json.dumps(old if changed == key else new))
                        score = client.score(root, name)
                        self.assertEqual(score['independent_pass'], changed is None)
                        self.assertEqual(score['passed'] == score['cases'], changed is None)
                for text in ('{"a":1,"a":2}', '{"a":true}', 'not JSON', '[]'):
                    (root/client.path(rows[0][0])).write_text(text)
                    self.assertIn(rows[0][0], client.score(root, name)['wrong_files'])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1', 0), Script) as server:
            bundle = Path(tmp).resolve()/'bundle'
            package(bundle)
            thread = threading.Thread(target=server.serve_forever, kwargs=dict(poll_interval=0.05), daemon=True)
            thread.start()
            try:
                for name, mode in [('harbour', 'normal'), ('studio', 'normal'),
                                   ('harbour', 'retry'), ('studio', 'weak')]:
                    with self.subTest(project=name, mode=mode):
                        server.project, server.mode = name, mode
                        server.calls, server.written = [], {}
                        result = client.run(name, bundle, server.server_port)
                        order = [r[0] for r in client.PROJECTS[name][2]]
                        if mode == 'retry':
                            order.insert(0, order[0])
                        self.assertEqual(server.calls, order)
                        self.assertEqual(result['status'], 'complete')
                        self.assertTrue(result['restarted'])
                        self.assertEqual(result['attempts'], len(order))
                        self.assertEqual(result['verified'], mode != 'weak')
                        self.assertEqual(result['false_pass'], mode == 'weak')
                        self.assertEqual(result['first_accepted'], 5 if mode == 'retry' else 6)
                        self.assertEqual(result['recovered'], int(mode == 'retry'))
                        self.assertEqual(result['generation_tps'], 42)
            finally:
                server.shutdown()
                thread.join()
