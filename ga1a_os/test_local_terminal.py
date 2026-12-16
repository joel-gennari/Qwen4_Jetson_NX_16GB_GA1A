"""Send synthetic chat turns only to a disposable loopback server."""
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import StringIO
import json
import os
import tempfile
import threading
import unittest
from unittest.mock import patch

from ga1a_os import local


class Console(StringIO):
    encoding = 'utf-8'

    def isatty(self):
        return True


def stream(content, finish='stop'):
    delta = dict(content=content, reasoning_content='private-thought')
    event = dict(choices=[dict(delta=delta, finish_reason=finish)])
    usage = b'data: {"choices":[],"usage":{"total_tokens":8}}\n\n'
    return b'data: ' + json.dumps(event).encode() + b'\n\n' + usage + b'data: [DONE]\n\n'


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        fixture = self.server.fixture
        body = json.loads(self.rfile.read(int(self.headers['Content-Length']))) if self.command == 'POST' else None
        fixture.calls.append((self.path, self.headers.get('Authorization'), body))
        self.send_response(fixture.status)
        if fixture.status == 302:
            self.send_header('Location', '/redirect')
        self.end_headers()
        if fixture.status != 200:
            payload = b'private-server-error'
        elif body is None:
            payload = json.dumps({'data': [{'id': name} for name in fixture.ids]}).encode()
        else:
            payload = fixture.replies.pop(0)
        self.wfile.write(payload)

    do_POST = do_GET


class LocalChat(unittest.TestCase):
    def setUp(self):
        self.calls, self.ids, self.replies, self.status = [], ['local/model'], [], 200
        server = HTTPServer(('127.0.0.1', 0), Handler)
        self.port = str(server.server_port)
        server.fixture = self
        thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

    def chat(self, commands, *args, key=''):
        output = Console()
        with tempfile.TemporaryDirectory() as home, \
                patch.dict(os.environ, HOME=os.path.realpath(home), GA1A_LOCAL_API_KEY=key, NO_COLOR='1'), \
                patch('sys.stdin', Console()), redirect_stdout(output), \
                patch('builtins.input', side_effect=[*commands, '/exit']):
            local.main(['--port', self.port, *args])
        return output.getvalue()

    def test_update_commands_never_reach_provider(self):
        self.replies = [stream('OK')]
        with patch('ga1a_os.updates.changelog', return_value='fixture'), \
                patch('ga1a_os.updates.latest', return_value='900.0.0') as check:
            out = self.chat(['/update on', '/update', '/changelog', '/update off', 'hello'])
        check.assert_called_once_with()
        self.assertIn('900.0.0 is available', out)
        self.assertEqual(self.calls[-1][2]['messages'], [dict(role='user', content='hello')])
        self.assertEqual(len(self.calls), 2)

    def test_exact_history_reset_status_and_auth(self):
        self.replies = [stream('Blue\x1b\r\x07\u202e sky'), stream('OK'), stream('Fresh')]
        out = self.chat(['/status', 'colour?', 'repeat', '/new', 'fresh'], key='fixture-key')
        self.assertIn('Local chat', out)
        self.assertIn('  GA1A  Blue sky\n', out)
        for text in ('fixture-key', 'private-thought', 'Jetson Orin', '\x1b', '\r', '\x07', '\u202e'):
            self.assertNotIn(text, out)
        self.assertEqual([x[0] for x in self.calls],
                         ['/inference/v1/models']*2 + ['/inference/v1/chat/completions']*3)
        self.assertEqual({x[1] for x in self.calls}, {'Bearer fixture-key'})
        self.assertEqual(self.calls[3][2], dict(model='local/model', stream=True, messages=[
            dict(role='user', content='colour?'), dict(role='assistant', content='Blue sky'),
            dict(role='user', content='repeat')]))
        self.assertEqual(self.calls[4][2]['messages'], [dict(role='user', content='fresh')])

    def test_local_guide_excludes_jetson_controls(self):
        out = self.chat(['/help', '/about'], '--model', 'other')
        self.assertIn('/about',out)
        self.assertIn('/changelog',out)
        self.assertNotIn('/live fast',out)
        self.assertNotIn('ga1a ask',out)
        self.assertEqual(self.calls,[])

    def test_explicit_model_without_discovery_or_key_and_no_partial_turn(self):
        self.replies = [stream('cut', 'length'), stream('answer')]
        self.chat(['first', 'second'], '--base', '/v1', '--model', 'other')
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.calls[1], ('/v1/chat/completions', None, dict(
            model='other', stream=True, messages=[dict(role='user', content='second')])))

    def test_pick_among_multiple_and_reject_bad_ids(self):
        self.ids = ['first', 'second']
        self.replies = [stream('OK')]
        self.chat(['0', '2', 'hello'])
        self.assertEqual(self.calls[-1][2]['model'], 'second')
        for self.ids in ([], ['unsafe\x1b'], ['unsafe\n'], [None]):
            with self.assertRaises(SystemExit):
                self.chat([])

    def test_error_messages_and_redirects(self):
        for self.status in (302, 401, 503):
            self.calls.clear()
            with self.assertRaises(SystemExit) as error:
                self.chat([], key='fixture-key')
            self.assertNotIn('fixture-key', str(error.exception))
            self.assertNotIn('private-server-error', str(error.exception))
            self.assertEqual(len(self.calls), 1)

    def test_invalid_key_never_reaches_server(self):
        with self.assertRaises(SystemExit) as error:
            self.chat([], key='fixture-key\r\nX-Fake: value')
        self.assertNotIn('fixture-key', str(error.exception))
        self.assertEqual(self.calls, [])

    def test_nontext_reply_no_execution_or_history(self):
        self.replies = [stream({'action': 'private-action'}), stream('OK')]
        out = self.chat(['/live on', 'prompt', 'again'])
        self.assertNotIn('private-action', out)
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(self.calls[-1][2]['messages'], [dict(role='user', content='again')])

    def test_invalid_targets_and_piped_input_fail_before_request(self):
        with redirect_stderr(StringIO()):
            for args in (['--base', 'https://example.invalid'], ['--port', '65536'], ['--port', '0']):
                with self.assertRaises(SystemExit):
                    self.chat([], *args)
        with patch('sys.stdin', StringIO('private')), self.assertRaises(SystemExit):
            local.main(['--port', self.port])
        self.assertEqual(self.calls, [])
