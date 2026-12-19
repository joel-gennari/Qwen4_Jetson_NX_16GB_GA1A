"""Local authenticated gateway tests with a synthetic one-slot engine."""
from contextlib import closing, contextmanager, redirect_stdout
from http.client import HTTPConnection
import io
import json
import threading
import unittest

from ga1a_os import ista_gateway, terminal


class Engine:
    context = 32768
    can_repair = True
    count = 12
    processing = False
    complete = True

    def __init__(self):
        self.calls = []
        self.lock = threading.Lock()

    @contextmanager
    def acquire(self):
        available = self.lock.acquire(False)
        try:
            yield available
        finally:
            if available:
                self.lock.release()

    @contextmanager
    def http(self, path, body=None):
        assert self.lock.locked()
        self.calls.append((path, body))
        if path == '/slots':
            result = [dict(n_ctx=self.context, is_processing=self.processing)]
        elif path == ista_gateway.COUNT:
            result = dict(input_tokens=self.count)
        elif path == ista_gateway.CHAT:
            data = (b'data: {"choices":[{"delta":{"reasoning_content":"private"}}]}\n\n'
                    b'data: {"choices":[{"delta":{"content":"cobalt"}}]}\n\n'
                    b'data: {"choices":[{"delta":{},"finish_reason":"stop"}],'
                    b'"timings":{"predicted_n":2,"prompt_n":12,"cache_n":0}}\n\n')
            yield io.BytesIO(data + (b'data: [DONE]\n\n' if self.complete else b''))
            return
        else:
            raise AssertionError(path)
        yield io.BytesIO(json.dumps(result).encode())


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()
        self.server = ista_gateway.gateway(self.engine, 'testkey', self.engine.acquire)
        self.port = self.server.__enter__()
        self.addCleanup(self.server.__exit__, None, None, None)
        self.body = dict(model='ista32', messages=[dict(role='user', content='Reply only with cobalt.')])

    def call(self, path, body=None, key='testkey', status=200, **headers):
        with closing(HTTPConnection('127.0.0.1', self.port, timeout=3)) as conn:
            if key:
                headers['Authorization'] = 'Bearer '+key
            conn.request('POST' if body else 'GET', path, json.dumps(body) if body else None, headers)
            with conn.getresponse() as result:
                data = result.read()
                self.assertEqual(result.status, status, data)
                self.assertNotIn(b'private', data)
                self.assertNotIn(b'testkey', data)
                return data if result.getheader('Content-Type') == 'text/event-stream' else json.loads(data)

    def test_auth_and_routes(self):
        for base in ('/v1', '/ga1a/v1'):
            self.call(base+'/models', key=None, status=401)
            self.call(base+'/chat/completions', self.body, key='wrong', status=401)
            self.call(base+'/models', Origin='http://example.test', status=401)
            models = self.call(base+'/models')['data']
            self.assertEqual([m['id'] for m in models], list(ista_gateway.MODELS))
        self.call('/slots', status=404)
        self.call('/ga1a/v1/preview', self.body, status=404)
        self.call('/v1/chat/completions', self.body, status=413, **{'Content-Length':'1048577'})
        self.assertFalse(self.engine.calls)

    def test_quick_direct_and_usage(self):
        result = self.call('/ga1a'+ista_gateway.CHAT, self.body)
        self.assertEqual(result['choices'][0]['message']['content'], 'cobalt')
        count, sent = self.engine.calls[-2:]
        self.assertEqual(count[1], dict(sent[1], stream=False))
        self.assertFalse(sent[1]['chat_template_kwargs']['enable_thinking'])
        self.assertIn('plain text', sent[1]['messages'][0]['content'])
        self.assertFalse(sent[1]['cache_prompt'])
        usage, = self.call('/ga1a/v1/usage')['requests']
        self.assertEqual(usage['id'], result['id'])
        self.assertEqual(usage['steps'][0]['completion_tokens'], 2)
        self.assertNotIn('cobalt', str(usage))
        self.call(ista_gateway.CHAT, dict(self.body, cache_prompt=True, slot_id=4))
        sent = self.engine.calls[-1][1]
        self.assertEqual(sent['messages'], self.body['messages'])
        self.assertNotIn('slot_id', sent)
        self.assertFalse(sent['cache_prompt'])

    def test_terminal(self):
        info = dict(model_port=8094, editor_port=self.port, api_key='testkey')
        for mode, expected in [('off', 0), ('short', 512), ('full', 1536)]:
            history = []
            with redirect_stdout(io.StringIO()):
                terminal.answer(info, history, 'Reply only with cobalt.', thinking=mode, direct=True)
            self.assertEqual(history[-1]['content'], 'cobalt')
            sent = self.engine.calls[-1][1]
            self.assertEqual(sent['messages'], history[:1])
            self.assertEqual(sent.get('reasoning_budget_tokens', 0), expected)

    def test_64k_identity_and_limits(self):
        self.engine.context = 65536
        self.assertEqual([m['id'] for m in self.call('/v1/models')['data']],
                         ['ista64','qwen4','qwen4-off'])
        self.call(ista_gateway.CHAT, self.body, status=400)
        self.body['model'] = 'ista64'
        self.test_guard()

    def test_guard(self):
        for mode, budget in [('standard', 512), ('deep', 4096), ('ultra', 8192)]:
            body = dict(self.body, ga1a_thinking=mode)
            self.engine.count = self.engine.context - (1024 if budget == 512 else budget+1024)
            counts = self.call('/ga1a'+ista_gateway.COUNT, body)
            self.assertTrue(counts['fits'])
            self.assertEqual(counts['remaining_tokens'], 0)
            self.call('/ga1a'+ista_gateway.CHAT, body)
            self.assertEqual(self.engine.calls[-1][1]['reasoning_budget_tokens'], budget)
            self.engine.count += 1
            self.assertEqual(self.call(ista_gateway.COUNT, body)['over_by_tokens'], 1)
            self.call(ista_gateway.CHAT, body, status=413)
            self.assertEqual(self.engine.calls[-1][0], ista_gateway.COUNT)
        self.engine.count = True
        self.call(ista_gateway.CHAT, self.body, status=502)
        self.assertEqual(self.engine.calls[-1][0], ista_gateway.COUNT)

    def test_invalid_busy_and_incomplete(self):
        for fields in (dict(ga1a_thinking='bad'), dict(ga1a_thinking='deep', max_tokens=1024),
                       dict(messages=[]), dict(stream='yes'), dict(tools=['bad'])):
            self.call(ista_gateway.CHAT, dict(self.body, **fields), status=400)
        with self.engine.lock:
            self.call(ista_gateway.CHAT, self.body, status=409)
            self.call(ista_gateway.COUNT, self.body, status=409)
        self.assertFalse(self.engine.calls)
        self.engine.processing = True
        self.call(ista_gateway.CHAT, self.body, status=409)
        self.engine.processing = False
        self.engine.complete = False
        self.call(ista_gateway.CHAT, self.body, status=502)
        data = self.call(ista_gateway.CHAT, dict(self.body, stream=True))
        self.assertIn(b'error', data)
        self.assertNotIn(b'[DONE]', data)
        self.assertFalse(self.engine.lock.locked())
