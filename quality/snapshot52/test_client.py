"""Run entirely in memory apart from an owned temporary log, guard and slot file."""
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quality.snapshot52 import client


class MockServer:
    def __init__(self, root, fault=None):
        self.root = root
        self.fault = fault
        self.now = 0.0
        self.tokens = []
        self.saved = []
        self.log = root/'server.log'
        self.log.touch()
        (root/'slots').mkdir(mode=0o700)
        (root/'guard.csv').write_text('max_C,available_MiB\n43,2200\n')
        self.payloads = []

    def clock(self):
        return self.now

    @staticmethod
    def render(messages):
        # The static transcript has an exact prefix boundary, like the active template.
        return ('Reasoning effort is set to off.\n' +
                ''.join(m['content'] + '\n' for m in messages))

    @staticmethod
    def tokenize(text):
        return list(map(ord, text.replace(' x', 'X').replace(' y', 'Y').replace(' z', 'Z')))

    def record(self, line):
        with self.log.open('a') as log:
            print(line, file=log)

    def action(self, op, name):
        path = self.root/'slots'/name
        reply = dict(id_slot=0, filename=name)
        if op == 'save':
            self.saved = self.tokens.copy()
            path.write_bytes(b'fake-slot')
            if self.fault == 'save-exception':
                raise OSError('private message')
            if self.fault != 'no-draft':
                self.record('appended the draft state')
            if self.fault != 'missing-both':
                self.record('appended 3 context checkpoint(s)')
            self.now += 4 if self.fault == 'slow' else .25
            return dict(reply, n_saved=len(self.saved), n_written=9,
                        timings=dict(save_ms=150))
        if self.fault == 'restore-error':
            return dict(error='simulated failure')
        if len(self.tokens) != client.SIDE:
            raise AssertionError('missing detour')
        self.tokens = self.saved.copy()
        self.record('restored the draft state')
        if self.fault == 'dropped':
            self.record('draft state in slot does not match the draft context - dropped')
        if self.fault not in ('no-checkpoints', 'missing-both'):
            self.record('restored 3 context checkpoint(s)')
        self.now += 1 if self.fault == 'slow' else .5
        return dict(reply, n_restored=len(self.tokens) + int(self.fault == 'restore-count'),
                    n_read=9-int(self.fault == 'restore-short'), timings=dict(restore_ms=400))

    def chat(self, body):
        messages = body['messages']
        self.payloads.append(body)
        follow = len(messages) == 3
        text = self.render(messages)
        ids = self.tokenize(text)
        self.record('qwen4_route=' + ('edits' if self.fault == 'route' else 'coding'))
        cached = len(self.tokens) if body['cache_prompt'] else 0
        if self.fault == 'cache-miss' and self.saved:
            cached = 0
        self.tokens = ids
        fresh = len(ids) - cached
        self.now += fresh/1000
        if follow:
            answer = '[174,826,593]'
            if self.saved and self.fault == 'whitespace':
                answer += ' '
            if self.saved and self.fault == 'leak':
                answer = '[174,826,4]'
        else:
            answer = '4' if 'apples' in text else '7'
        count = 8 if follow and self.fault != 'no-proposals' else 0
        times = dict(prompt_ms=fresh, predicted_ms=5, prompt_n=fresh, cache_n=cached,
                     draft_n=count, draft_n_accepted=0 if self.fault == 'no-accept' else count//2, predicted_n=9 if follow else 1)
        packet = dict(choices=[dict(delta=dict(content=answer),
                                    finish_reason='stop' if follow else 'length')], timings=times)
        result = b'data: ' + json.dumps(packet).encode() + b'\n'
        if self.fault != 'truncated':
            result += b'data: [DONE]\n'
        return io.BytesIO(result)

    def __call__(self, path, body=None):
        if path == 'slots':
            result = [dict(id=0, is_processing=self.fault == 'busy', speculative=True,
                           n_ctx=32768, n_prompt_tokens=len(self.tokens))]
        elif path == 'health':
            result = dict(status='ok')
        elif path == 'apply-template':
            result = dict(prompt=self.render(body['messages']))
        elif path == 'tokenize':
            result = dict(tokens=self.tokenize(body['content']))
        elif path.startswith('slots/0?action='):
            result = self.action(path.split('=')[-1], body['filename'])
        elif path == 'v1/chat/completions':
            return self.chat(body)
        else:
            raise AssertionError(path)
        return io.BytesIO(json.dumps(result).encode())


class ClientTests(unittest.TestCase):
    def fixture(self, fault=None):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        server = MockServer(root, fault)
        return client.Trial(root, server), server

    def test_control_and_snapshot(self):
        lab, server = self.fixture()
        with patch.object(client.time, 'monotonic', server.clock):
            report = lab.run()
        self.assertTrue(report['eligible'])
        runs = report['runs']
        self.assertEqual(len(runs), 10)
        self.assertEqual([x['arm'] for x in runs[3:]],
                         ['warm', 'cold', 'snapshot', 'snapshot', 'cold', 'cold', 'snapshot'])
        for run in runs:
            self.assertEqual(run['prefix']['fresh'], run['size'])
            self.assertEqual(run['return']['reused'], 0 if run['arm'] == 'cold' else run['size'])
            if run['arm'] != 'warm':
                self.assertEqual(run['side']['fresh'], 800)
        snapshot = report['medians']['snapshot']
        self.assertAlmostEqual(snapshot['combined_s'], .75)
        self.assertAlmostEqual(snapshot['server_combined_s'], .55)
        self.assertEqual(snapshot['bytes'], 9)
        self.assertEqual(snapshot['reused'], 25000)
        self.assertEqual(report['medians']['cold']['reused'], 0)
        self.assertEqual(list(lab.slots.iterdir()), [])
        self.assertNotIn('Alder', json.dumps(report))
        self.assertNotIn('[174,826,593]', json.dumps(report))
        returns = [p for p in server.payloads if len(p['messages']) == 3][-7:]
        for body in returns:
            self.assertEqual(dict(body, cache_prompt=False), dict(returns[0], cache_prompt=False))

    def test_speed_threshold(self):
        lab, server = self.fixture('slow')
        with patch.object(client.time, 'monotonic', server.clock):
            report = lab.run()
        self.assertTrue(report['ok'])
        self.assertFalse(report['eligible'])

    def test_smoke_only(self):
        lab, _ = self.fixture()
        report = lab.run(smoke_only=True)
        self.assertTrue(report['ok'] and report['smoke_passed'])
        self.assertFalse(report['eligible'])
        self.assertEqual(len(report['runs']), 3)
        self.assertEqual(len(report['fixtures']), 1)

    def test_smoke_rejects_faults_before_full(self):
        for fault in ('no-accept', 'missing-both', 'busy', 'route', 'save-exception', 'no-draft', 'dropped', 'restore-count',
                      'restore-short', 'restore-error', 'no-checkpoints', 'leak', 'whitespace',
                      'cache-miss', 'no-proposals', 'truncated'):
            with self.subTest(fault=fault):
                lab, server = self.fixture(fault)
                with self.assertRaises((client.Rejected, OSError)):
                    lab.run()
                self.assertFalse(lab.report['eligible'] or lab.report['ok'])
                self.assertFalse(lab.report.get('smoke_passed'))
                self.assertFalse(any(x['size'] == 25000 for x in lab.report['runs']))
                self.assertEqual(list(lab.slots.iterdir()), [])

    def test_guard_and_existing_files(self):
        for line in ('75,2200', '45,1199', 'nan,2200', ''):
            lab, _ = self.fixture()
            (lab.root/'guard.csv').write_text('max_C,available_MiB\n'+line+'\n')
            with self.assertRaises(client.Rejected):
                lab.run()
        lab, _ = self.fixture()
        existing = lab.slots/'smoke.bin'
        existing.write_text('unchanged')
        with self.assertRaises(client.Rejected):
            lab.run()
        self.assertEqual(existing.read_text(), 'unchanged')
