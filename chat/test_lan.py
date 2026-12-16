"""One synthetic helper and a fake model. Never contact the installed server."""
import argparse
from http.client import HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import tempfile
import threading
import unittest
from unittest.mock import patch

import lan
import server
from test_server import fixture, mock_model


class AccessTests(unittest.TestCase):
    def test_bind_and_project_scope(self):
        self.assertEqual(lan.address('127.0.0.1'), '127.0.0.1')
        for invalid in ('0.0.0.0', '8.8.8.8', 'localhost', '::', '127.0.0.1:8094'):
            with self.assertRaises((ValueError, argparse.ArgumentTypeError)):
                lan.address(invalid)
        with tempfile.TemporaryDirectory() as d:
            root = fixture(Path(d).resolve())
            self.assertEqual(lan.project(root), root)
            sub = root / 'sub'
            sub.mkdir()
            with self.assertRaises(ValueError):
                lan.project(sub)

    def test_plain_chat_has_no_project(self):
        chat = server.Chat(None)
        rows = []
        with patch.object(server, 'retrieve') as search, patch.object(server.memory, 'list_notes') as notes, \
                patch.object(server, 'capacity', return_value=32768), patch.object(server, 'post', side_effect=mock_model) as post:
            for op in ('save', 'forget', 'dismiss'):
                with self.assertRaises(ValueError):
                    chat.action(dict(op=op), rows.append)
            with self.assertRaises(ValueError):
                chat.plan('question', 'focus')
            chat.ask('question', 'off', rows.append)
            self.assertEqual(post.call_args.args[1]['messages'], [dict(role='user', content='question')])
            self.assertFalse(chat.state()['project'])
            self.assertFalse(chat.proposals)
            search.assert_not_called()
            notes.assert_not_called()


class Model(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        self.server.calls.append((self.path, self.headers, body))
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        self.wfile.write(b'data: first\n\n')
        self.wfile.flush()
        self.server.resume.wait(4)
        self.wfile.write(b'data: [DONE]\n\n')

    do_POST = do_GET


@unittest.skipUnless(shutil.which('caddy'), 'Install Caddy for the real HTTPS proxy check')
class GatewayTests(unittest.TestCase):
    def test_https(self):
        ip = '127.0.0.1'
        with socket.socket() as sock:
            sock.bind((ip, 0))
            port = sock.getsockname()[1]
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, HOME=str(Path(d).resolve())), \
                ThreadingHTTPServer((ip, 0), Model) as model, server.serve(fixture(Path.home())) as http:
            model.calls = []
            model.resume = threading.Event()
            threading.Thread(target=model.serve_forever, daemon=True).start()
            try:
                with lan.gateway(http, ip, port, model.server_port) as (_, key, ca):
                    context = ssl.create_default_context(cafile=str(ca))

                    def request(path, code, headers=None, body=None, stream=False):
                        conn = HTTPSConnection(ip, port, context=context, timeout=2)
                        try:
                            conn.request('GET' if body is None else 'POST', path, body, headers or {})
                            response = conn.getresponse()
                            self.assertEqual(response.status, code, path)
                            if stream:
                                self.assertEqual(response.readline(), b'data: first\n')
                                model.resume.set()
                            return response.read()
                        finally:
                            conn.close()

                    browser = {'Origin': http.origin, 'X-Session': http.key}
                    api = {'Authorization': 'Bearer ' + key}
                    state = b'{"op":"state"}'
                    for path in ('/', '/app.css', '/app.js', '/folders.js', '/documents.js', '/preview.html'):
                        page = request(path, 200)
                        for credential in (key, http.key):
                            self.assertNotIn(credential.encode(), page)
                    review_key = http.review_link.split('#')[1]
                    review = {'X-Review-Key':review_key}
                    page = request('/ga1a/review',200)
                    for credential in (key,http.key,review_key):
                        self.assertNotIn(credential.encode(),page)
                    for headers in (api,browser,{'X-Review-Key':'incorrect'}):
                        request('/ga1a/review/status',403,headers)
                    self.assertEqual(json.loads(request('/ga1a/review/status',200,review))['state'],'waiting')
                    request('/api',403,review,state)
                    request('/ga1a/v1/usage',401,review)
                    request('/ga1a/v1/usage',401,browser)
                    self.assertEqual(json.loads(request('/ga1a/v1/usage',200,api)),{'requests':[]})
                    request('/ga1a/v1/models',401,review)
                    request('/api', 403, api, state)
                    request('/api', 403, {**browser, 'X-Session': key}, state)
                    request('/api', 403, {**browser, 'Origin': 'https://example.org'}, state)
                    self.assertEqual(json.loads(request('/api', 200, browser, state))['name'], http.chat.root.name)
                    waiting = http.chat.review_gate.reserve()
                    request('/v1/models', 401)
                    request('/v1/messages', 401, {'X-Api-Key': http.key}, b'{}')
                    request('/v1/responses', 401, browser, b'{}')
                    request('/ga1a/v1/models', 401, browser)
                    request('/ga1a/v1/chat/completions', 401, browser, b'{}')
                    request('/ga1a/v1/chat/completions/input_tokens', 401, browser, b'{}')
                    request('/ga1a/v1/chat/completions/input_tokens', 400, api, b'{}')
                    self.assertFalse(waiting.cancelled())
                    request('/ga1a/v1/responses', 404, api, b'{}')
                    self.assertEqual(json.loads(request('/ga1a/v1/models', 200, api))['data'][0]['id'], 'qwen4')
                    request('/ga1a/v1/chat/completions', 400, {'X-Api-Key': key}, b'{}')
                    for path in ('/props', '/slots', '/tokenize', '/v1/chat/completions/control', '/v1/models'):
                        request(path, 404, api, b'{}')
                    self.assertFalse(model.calls)
                    request('/v1/models', 200, {**api,**review}, stream=True)
                    for path in ('chat/completions', 'responses', 'messages', 'messages/count_tokens',
                                 'responses/input_tokens', 'chat/completions/input_tokens'):
                        auth = {'X-Api-Key': key} if path.startswith('messages') else api
                        body = b'{"model":"qwen4","stream":true}'
                        queued = http.chat.review_gate.reserve()
                        request('/v1/' + path, 200, auth, body)
                        self.assertTrue(queued.cancelled(),path)
                        route, _, received = model.calls[-1]
                        self.assertEqual((route, received), ('/v1/' + path, body))
                    for _, headers, _ in model.calls:
                        self.assertEqual(headers['Host'], f'{ip}:{model.server_port}')
                        for name in ('X-Api-Key', 'Authorization', 'X-Session', 'X-Review-Key'):
                            self.assertNotIn(name, headers)
            finally:
                model.resume.set()
                model.shutdown()


if __name__ == '__main__':
    unittest.main()
