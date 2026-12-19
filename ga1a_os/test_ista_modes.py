"""Workstation controls with a scripted peer. Never connect to the board."""
from contextlib import contextmanager, redirect_stdout
from io import BytesIO, StringIO
import json
import unittest
from unittest.mock import Mock, patch

from ga1a_os import desktop, desktop_peer, ista_session as remote, terminal


class Controls(unittest.TestCase):
    def setUp(self):
        self.out = StringIO()
        output = redirect_stdout(self.out)
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)
        self.link = Mock(live=True, pending=None, paired=True)
        self.link.read.return_value = (None, None)
        self.link.request.side_effect = lambda op, data=None: data if op == 'model' else None
        self.app = desktop.Session(None, self.link, Mock(), True)

    def test_coding_hint_is_local_and_once(self):
        draft = desktop.Draft(self.app)
        text = 'Write a Python function to sort a list'
        draft.update(text)
        self.assertIn(desktop.CODING_HINT, draft.snapshot()[1])
        draft.update('Write a poem')
        self.assertNotIn(desktop.CODING_HINT, draft.snapshot()[1])
        draft.update(text)
        self.link.read.side_effect = [('frame',[self.app.revision,'Thinking',['work']]), (None,None)]
        self.assertEqual(draft.snapshot()[1], [desktop.CODING_HINT,'work'])
        self.app.turn(text, draft)
        self.link.request.assert_called_once_with('chat', [text, True, 'off'])
        self.assertNotIn(desktop.CODING_HINT, str(self.link.mock_calls))
        self.assertNotIn(desktop.CODING_HINT, self.out.getvalue())
        self.link.read.side_effect = None
        other = desktop.Draft(self.app)
        other.update(text)
        self.assertNotIn(desktop.CODING_HINT, other.snapshot()[1])
        self.assertEqual(self.app.model, 'qwen4')

    def test_plain_terminal_and_ista_suppression(self):
        text = '/code Implement a binary search'
        self.app.turn(text)
        self.app.turn(text)
        self.assertEqual(self.out.getvalue().count(desktop.CODING_HINT), 1)
        for model in ('ista','ista32'):
            self.app.turn('/model '+model)
            self.app.suggested = False  # Verify the model guard independently of the session flag.
            draft = desktop.Draft(self.app)
            draft.update(text)
            self.assertNotIn(desktop.CODING_HINT, draft.snapshot()[1])
            self.app.turn(text, draft)
            self.assertEqual(self.out.getvalue().count(desktop.CODING_HINT), 1)

    def test_hint_uses_only_coding_intent(self):
        for q in ('Fix main.py', 'Build a web app', 'Create a CSS layout', '/code parse input',
                  'Can you help me code a game?', 'Implement quicksort',
                  '/project debug jobs/loader.ts', 'def square(x): pass'):
            self.assertTrue(desktop.coding_request(q), q)
        for q in ('hello', '/open main.py', '/remember fix main.py', '/model ista32',
                  'Write a poem about Python', 'What is my zip code?', 'Edit README.md'):
            self.assertFalse(desktop.coding_request(q), q)
        self.link.pending = 'short'
        self.assertFalse(self.app.recommend_ista('Fix main.py', 'project'))

    def test_thinking_controls_and_one_turn(self):
        with self.assertRaises(ValueError):
            self.app.turn('/think deep')
        self.app.turn('/think full')
        self.app.turn('/model ista32')
        self.assertEqual(self.app.thinking, 'quick')
        self.app.turn('/think standard')
        draft = desktop.Draft(self.app)
        draft.update('Hello')
        draft.cycle_thinking()
        self.assertIn('Deep', draft.snapshot()[0])
        draft.cycle_thinking()
        self.assertIn('Ultra', draft.snapshot()[0])
        self.app.turn('Hello', draft)
        self.link.request.assert_called_with('chat', ['Hello', False, 'ultra'])
        self.app.turn('Next')
        self.link.request.assert_called_with('chat', ['Next', False, 'short'])
        self.app.turn('/think ultra')
        self.app.turn('/model qwen4')
        self.assertEqual(self.app.thinking, 'full')
        self.app.turn('/model ista32')
        self.assertEqual(self.app.thinking, 'ultra')
        self.app.turn('/model ista')
        self.assertEqual(self.app.thinking, 'short')
        self.assertIn('Ultra needs 32K', self.out.getvalue())
        with self.assertRaisesRegex(ValueError, 'ista32'):
            self.app.turn('/think ultra')
        self.app.turn('/think deep')
        self.app.turn('/model ista32')
        self.assertEqual(self.app.thinking, 'deep')
        self.app.turn('/think short')
        self.assertEqual(self.app.thinking, 'short')

    def test_standalone_mode_and_signature(self):
        self.app.turn('/model ista32')
        task = 'Implement a Python function. def add(x,y): return 0'
        for mode in ('deep','ultra'):
            self.app.turn('/think '+mode)
            self.app.turn('/repair '+task)
            self.assertEqual(self.link.request.call_args.args[1][1], mode)
            self.app.turn(task)
            args = self.link.request.call_args.args[1]
            self.assertEqual((args[2], args[-1]), (mode,'signature'))


class Transport(unittest.TestCase):
    def model(self, context=32768):
        libs = (*remote.LIBS[:-1],remote.REPAIR_ROUTER) if context in (32768,65536) else remote.LIBS
        model = remote.Ista(Mock(), None, terminal, context, libs)
        model.child.poll.return_value = None
        self.calls = []
        self.count = 100

        @contextmanager
        def http(path, body=None):
            if path == '/health':
                yield BytesIO(b'{"status":"ok"}')
            elif path.endswith('/input_tokens'):
                yield BytesIO(json.dumps(dict(input_tokens=self.count)).encode())
            else:
                self.calls.append(body)
                yield BytesIO(b'data: {"choices":[{"delta":{"content":"ok"},"finish_reason":"stop"}]}\ndata: [DONE]\n')
        model.http = http
        return model

    def test_creation_budget_and_input_guard(self):
        for size, output in ((8192, 3072), (32768, 8192), (65536, 8192)):
            model = self.model(size)
            for mode, budget in [('off', 0), ('short', 512), ('deep', 4096)]:
                self.count = size - budget - output
                with redirect_stdout(StringIO()):
                    model.answer([], 'task', mode, quiet=True, create=True)
                    self.count += 1
                    with self.assertRaisesRegex(remote.SwitchError, 'reserved'):
                        model.answer([], 'task', mode, quiet=True, create=True)
                self.assertEqual(self.calls[-1]['max_tokens'], budget + output)

    def test_boundaries_and_no_silent_downgrade(self):
        for size in (8192,32768,65536):
            model = self.model(size)
            for mode, budget, reply in [('short',512,1024), ('deep',4096,5120), ('ultra',8192,9216)]:
                if reply > size:
                    with self.assertRaisesRegex(remote.SwitchError, '32K'):
                        model.answer([], 'q', mode)
                    continue
                self.count = size-reply
                with redirect_stdout(StringIO()):
                    model.answer([], 'q', mode)
                    self.count += 1
                    with self.assertRaisesRegex(remote.SwitchError, f'{reply:,} reserved'):
                        model.answer([], 'q', mode)
                payload = self.calls[-1]
                self.assertEqual((payload['max_tokens'],payload['reasoning_budget_tokens']), (reply,budget))
                self.assertTrue(payload['chat_template_kwargs']['enable_thinking'])
            self.assertEqual(len(self.calls), 2 if size == 8192 else 3)

    def test_extended_modes_through_legacy_terminal(self):
        model = self.model()
        @contextmanager
        def session(*args):
            yield lambda profile: model
        for mode,budget in [('deep',4096),('ultra',8192)]:
            events = [('model','ista32'),('status',mode),('repair',['function',mode]),
                      ('pair',['approved',mode]),('project',['excerpt',mode]),
                      ('chat',['hello',False,mode])]
            with patch.object(desktop_peer,'ista_session',session), patch.object(desktop_peer,'send') as send:
                desktop_peer.run(events, Mock(), terminal, Mock(), Mock())
            output = [c.args for c in send.call_args_list]
            self.assertFalse(any(k in ('error','fatal') for k,_ in output))
            self.assertIn(('text', f'  ISTA · {mode.title()}  '), output)
            self.assertIn(f'{32768-budget-1024:,} input', str(output))
            self.assertEqual([p['presence_penalty'] for p in self.calls], [0,0,1.5,1.5])
            self.assertEqual([p['reasoning_budget_tokens'] for p in self.calls], [budget]*4)
            self.calls.clear()
