"""Loopback only. No model, network service or saved replies needed."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import unittest

from ga1a_worker.provider import Busy, Interrupted, InvalidReply, LocalModel, Unavailable


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, value, status=200):
        payload = json.dumps(value).encode()
        self.send_response(status)
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self.assert_path('/slots')
        self.respond([dict(n_ctx=self.server.limit, is_processing=self.server.busy)])

    def assert_path(self, path):
        if self.path != path:
            raise AssertionError(self.path)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path == '/v1/chat/completions/input_tokens':
            self.server.counted = body
            self.respond(dict(input_tokens=96))
        else:
            self.assert_path('/v1/chat/completions')
            self.server.sent = body
            self.server.arrived.set()
            if self.server.block:
                self.server.release.wait(4)
                return
            self.respond(self.server.reply, self.server.status)


class ProviderTests(unittest.TestCase):
    def setUp(self):
        s = self.server = ThreadingHTTPServer(('127.0.0.1', 0), Endpoint)
        s.limit, s.busy, s.block, s.status = 128, False, False, 200
        s.arrived, s.release = threading.Event(), threading.Event()
        s.reply = dict(choices=[dict(finish_reason='stop', message=dict(content='ok', reasoning_content='discard'))],
                       timings=dict(predicted_n=4, predicted_ms=30))
        thread = threading.Thread(target=s.serve_forever, kwargs={'poll_interval': .02}, daemon=True)
        thread.start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.addCleanup(s.release.set)
        self.model = LocalModel(port=s.server_port, timeout=3)

    def prepare(self):
        return self.model.prepare([dict(role='user', content='sample')], max_tokens=32, thinking=12)

    def test_known_budget(self):
        prepared = self.prepare()
        answer, usage = self.model.complete(prepared)
        self.assertEqual(answer, 'ok')
        self.assertEqual(usage['tokens'], 4)
        self.assertEqual(usage['generation_ms'], 30)
        self.assertNotIn('discard', str(usage))
        self.assertEqual(self.server.sent, self.server.counted)
        self.assertEqual(self.server.sent['reasoning_budget_tokens'], 12)

    def test_capacity(self):
        prepared = self.prepare()
        self.server.limit -= 1
        with self.assertRaises(ValueError):
            self.prepare()
        with self.assertRaises(Busy):
            self.model.complete(prepared)
        self.server.busy = True
        with self.assertRaises(Busy):
            self.prepare()
        self.assertFalse(self.server.arrived.is_set())

    def test_cutoff_and_busy(self):
        prepared = self.prepare()
        self.server.reply['choices'][0]['finish_reason'] = 'length'
        with self.assertRaises(InvalidReply):
            self.model.complete(prepared)
        self.server.status = 503
        with self.assertRaises(Busy):
            self.model.complete(prepared)
        self.server.status = 302
        with self.assertRaises(Unavailable):
            self.model.complete(prepared)

    def test_interrupt(self):
        self.server.block = True
        with self.assertRaises(Interrupted):
            self.model.complete(self.prepare(), cancelled=self.server.arrived.is_set)
        self.assertTrue(self.server.arrived.is_set())
