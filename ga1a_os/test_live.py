"""Disposable loopback terminal, gateway and model. No Jetson traffic."""
from contextlib import redirect_stdout
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
import json
import secrets
import sys
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ga1a_os import headless, live, terminal
from ga1a_os.typing_preview import Preview


class Model(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'[{"n_ctx":32768,"is_processing":false}]')

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.send_response(200)
        self.end_headers()
        if self.path.endswith('/input_tokens'):
            self.wfile.write(b'{"input_tokens":30}')
            return
        planner = body.get('reasoning_budget_tokens') == 256
        self.server.hints.append(body.get('ga1a_live'))
        self.server.budgets.append(body.get('reasoning_budget_tokens', 0))
        self.server.calls.append('plan' if planner else 'answer')
        if planner:
            self.server.allow.wait(2)
        else:
            self.server.finish.wait(2)
        reply = self.server.plan if planner else 'answer'
        event = dict(choices=[dict(delta=dict(content=reply,reasoning_content='hidden' if self.server.signal else ''),finish_reason='stop')])
        try:
            self.wfile.write(b'data: '+json.dumps(event).encode()+b'\n\ndata: [DONE]\n\n')
        except OSError:
            pass


def wait_for(check):
    end = time.monotonic()+3
    while not check():
        if time.monotonic()>end:
            raise AssertionError('Timeout waiting for preview fixture')
        time.sleep(.01)


class LiveTests(unittest.TestCase):
    text = 'Count the green apples.'

    @classmethod
    def setUpClass(cls):
        # The legacy chat server imports chat/lab.py as "lab". Isolate
        # that alias from the benchmark package used by installer tests.
        imports = patch.dict(sys.modules)
        imports.start()
        cls.addClassCleanup(imports.stop)
        sys.modules.pop('lab', None)
        _, cls.editor = headless.gateway_modules()
        cls.model = ThreadingHTTPServer(('127.0.0.1',0), Model)
        threading.Thread(target=cls.model.serve_forever,daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.model.shutdown()
        cls.model.server_close()

    def setUp(self):
        self.model.calls = []
        self.model.budgets = []
        self.model.signal = True
        self.model.hints = []
        self.model.allow = threading.Event()
        self.model.allow.set()
        self.model.finish = threading.Event()
        self.model.finish.set()
        self.model.plan = 'Task: Count green fruit\nPlan: Check colours\nAsk: NONE'
        key = secrets.token_hex()
        context = self.editor.serve(key,model_port=self.model.server_port,idle=False)
        api = context.__enter__()
        self.addCleanup(context.__exit__,None,None,None)
        self.engine = api.engine
        api.engine.live = live.Live(self.editor,self.engine)
        self.info = dict(editor_port=api.server_port, api_key=key, model_port=8094)
        runtime = SimpleNamespace(STATE=None,session=lambda state: self.info)
        self.preview = Preview(runtime, [], delay=.02)
        self.addCleanup(self.preview.close)

    def ready(self):
        self.preview.update(self.text)
        wait_for(lambda: self.preview.ticket)
        wait_for(lambda: 'ready' in self.preview.snapshot()[0])
        return self.preview.submit(self.text)

    def send(self, ticket, text=None, history=None):
        with redirect_stdout(StringIO()):
            terminal.answer(self.info, history or [], text or self.text, ticket=ticket)

    def test_exact_match_reuses_both_steps_once(self):
        ticket = self.ready()
        self.assertEqual(self.engine.usage.recent(), [])
        self.assertEqual(self.model.calls, ['plan','answer'])
        self.assertNotIn('hidden', str(self.preview.snapshot()))
        self.assertEqual(self.preview.snapshot()[1], ['answer'])
        self.send(ticket)
        self.assertEqual(self.model.calls, ['plan','answer'])
        steps, = [r['steps'] for r in self.engine.usage.recent()]
        self.assertEqual([step['reused'] for step in steps], [True,True])
        self.send(ticket)
        self.assertEqual(self.model.calls[-2:], ['plan','answer'])

    def test_ideas_are_local_until_loaded_and_disabled_during_decisions(self):
        self.assertIsNone(self.preview.next_idea())
        for history in ([], [dict(role='assistant',content='GA1A decision fixture')]):
            preview = Preview(None, history, direct=True)
            self.addCleanup(preview.close)
            idea = preview.next_idea()
            if history:
                self.assertIsNone(idea)
            else:
                self.assertIn(idea,preview.snapshot()[1][0])
                self.assertNotEqual(idea,preview.next_idea())
            self.assertIsNone(preview.due)
        self.assertEqual(self.model.calls, [])

    def test_changed_history_discards(self):
        ticket = self.ready()
        self.send(ticket,history=[dict(role='user',content='Use red'),dict(role='assistant',content='Ok')])
        self.assertEqual(self.model.calls, ['plan','answer','plan','answer'])

    def test_reversal_before_submit(self):
        ticket = self.ready()
        self.preview.update('Count red apples instead.')
        self.assertNotIn('green', str(self.preview.snapshot()))
        self.assertIsNone(self.preview.submit('Count red apples instead.'))
        self.send(ticket,'Count red apples instead.')
        self.assertEqual(self.model.calls[-2:], ['plan','answer'])

    def test_unsent_ambiguity_never_registers_a_decision(self):
        self.model.plan = 'Task: Select colour\nPlan: Count apples\nAsk: Which colour? | Assume: Green'
        self.ready()
        self.assertIn('Which colour?',str(self.preview.snapshot()))
        self.assertIsNone(self.engine.pending)
        self.assertEqual(self.model.calls,['plan'])
        self.preview.close()
        wait_for(lambda: self.engine.live.ready is None)

    def test_interrupted_check_gives_way_to_foreground(self):
        self.model.allow.clear()
        self.preview.update(self.text)
        wait_for(lambda: self.model.calls)
        self.engine.gate.interrupt()
        self.preview.cancel()
        self.model.allow.set()
        wait_for(lambda: self.engine.gate.project is None)
        self.assertFalse(self.preview.ticket)
        self.assertIsNone(self.engine.live.ready)
        self.assertEqual(self.engine.usage.recent(), [])

    def test_commands_and_busy_gate(self):
        self.preview.update('/calculate 12345')
        self.assertIsNone(self.preview.due)
        self.engine.gate.enter()
        try:
            self.preview.update(self.text)
            wait_for(lambda: self.preview.snapshot()[0].startswith('Waiting for the model'))
            self.assertEqual(self.model.calls, [])
        finally:
            self.engine.gate.leave()
        wait_for(lambda: self.preview.ticket)

    def test_enter_during_generation_takes_over_exact_stream(self):
        self.model.finish.clear()
        self.preview.update(self.text)
        wait_for(lambda: self.preview.ticket and 'answer' in self.model.calls)
        ticket = self.preview.submit(self.text)
        threading.Timer(.15,self.model.finish.set).start()
        self.send(ticket)
        self.assertEqual(self.model.calls, ['plan','answer'])
        self.assertTrue(self.engine.usage.recent()[0]['steps'][-1]['reused'])

    def test_edited_answer_never_reused(self):
        ticket = self.ready()
        self.preview.update('Only count the blue apples.')
        self.assertNotIn('answer',self.preview.snapshot()[1])
        self.preview.cancel()
        wait_for(lambda: self.engine.live.ready is None)
        self.send(ticket)
        self.assertEqual(self.model.calls, ['plan','answer','plan','answer'])

    def test_auth_required(self):
        conn = HTTPConnection('127.0.0.1',self.info['editor_port'],timeout=2)
        self.addCleanup(conn.close)
        conn.request('POST','/ga1a/v1/preview','{}')
        self.assertEqual(conn.getresponse().status,401)

    def direct(self, text, ticket=None):
        out = StringIO()
        with redirect_stdout(out):
            terminal.answer(self.info, [], text, ticket=ticket, direct=True)
        self.assertIn('answer', out.getvalue())

    def test_fast_preview_uses_same_answer_as_immediate_enter(self):
        self.preview.direct = True
        self.direct(self.text)
        ticket = self.ready()
        self.assertEqual(self.preview.snapshot()[1], ['answer'])
        self.direct(self.text, ticket)
        self.assertEqual(self.model.calls, ['answer', 'answer'])
        latest = self.engine.usage.recent()[0]['steps']
        self.assertEqual(len(latest), 1)
        self.assertTrue(latest[0]['reused'])

    def test_checkpoint_hint_scoped_to_fast_edits(self):
        self.preview.direct = True
        self.ready()
        self.assertEqual(self.model.hints, [None])
        self.text += ' Count again.'
        ticket = self.ready()
        self.direct(self.text, ticket)
        self.assertEqual(self.model.hints, [None, True])
        self.assertTrue(self.engine.usage.recent()[0]['steps'][0]['reused'])
        self.direct(self.text)
        self.assertEqual(self.model.hints, [None, True, None])

    def test_automatic_guidance_precedes_edit_only_in_fast_mode(self):
        for question in ('Create an HTML image of a town at dusk.',
                         'Build a landing page for the village coffee shop.'):
            messages = [dict(role='user', content='Use a soft palette.'),
                        dict(role='assistant', content='OK'), dict(role='user', content=question)]
            request = self.editor.payload(dict(model='qwen4-off', messages=messages))
            normal = self.editor.guided(request, False)['messages']
            fast = self.editor.guided(request, False, direct=True)['messages']
            self.assertEqual(request['messages'], messages)
            self.assertEqual(fast[:-1], messages[:-1])
            self.assertTrue(normal[-1]['content'].startswith(question+'\n\n'))
            guidance = normal[-1]['content'][len(question)+2:]
            self.assertEqual(fast[-1], dict(role='user', content=guidance+'\n\nUser request (respect all constraints):\n'+question))
        self.preview.direct = True
        self.text = question
        self.direct(question, self.ready())
        self.assertEqual(self.model.calls, ['answer'])
        self.assertTrue(self.engine.usage.recent()[0]['steps'][0]['reused'])

    def test_short_or_explicit_guidance_stays_in_place(self):
        for question in ('/frontend Create a page with a table.', 'Count apples.', 'Reply only with OK.'):
            data = dict(messages=[dict(role='user', content=question)])
            self.assertEqual(self.editor.guided(data, False, direct=True), self.editor.guided(data, False))

    def test_space_resets_delay_and_sentence_finishes_fast(self):
        from unittest.mock import patch
        preview = self.preview
        preview.direct, preview.delay = True, .32
        with preview.lock, patch('ga1a_os.typing_preview.time.monotonic', return_value=10):
            preview.update('Create an image')
            self.assertAlmostEqual(preview.due, 10.18)
            preview.update('Create an image ')
            self.assertAlmostEqual(preview.due, 10.18)
            preview.update('Create an image.')
            self.assertAlmostEqual(preview.due, 10.012)
            preview.update('Create an image. ')
            self.assertAlmostEqual(preview.due, 10.012)
            preview.update('Create an image. With')
            self.assertAlmostEqual(preview.due, 10.18)
            preview.cancel()
            self.assertIsNone(preview.due)

    def test_current_turn_cycle_invalidates_old_reply(self):
        self.preview.direct = True
        old = self.ready()
        for mode in ('short', 'full', 'off'):
            self.preview.cycle_thinking()
            self.assertEqual(self.preview.thinking, mode)
            self.assertEqual(self.preview.text, self.text)
            wait_for(lambda: 'Reply ready' in self.preview.snapshot()[0])
            self.assertNotEqual(self.preview.ticket, old)
            self.assertEqual(self.preview.snapshot()[1], ['answer'])
            old = self.preview.ticket
        self.direct(self.text, old)
        self.assertEqual(self.model.budgets, [0, 512, 1536, 0])
        self.assertTrue(self.engine.usage.recent()[0]['steps'][0]['reused'])

    def test_checked_thinking_uses_an_independent_budget(self):
        self.preview.cycle_thinking()
        ticket = self.ready()
        with redirect_stdout(StringIO()) as output:
            terminal.answer(self.info, [], self.text, ticket=ticket, thinking='short')
        self.assertNotIn('hidden', output.getvalue())
        self.assertEqual(self.model.budgets, [256, 512])
        self.assertTrue(all(s['reused'] for s in self.engine.usage.recent()[0]['steps']))

    def test_changed_thinking_cannot_claim_off_ticket(self):
        self.preview.direct = True
        ticket = self.ready()
        with redirect_stdout(StringIO()):
            terminal.answer(self.info, [], self.text, ticket=ticket, thinking='full', direct=True)
        self.assertEqual(self.model.budgets, [0, 1536])
        self.assertFalse(self.engine.usage.recent()[0]['steps'][0].get('reused'))

    def test_preview_rejects_missing_reasoning_signal(self):
        self.preview.direct = True
        self.model.signal = False
        self.preview.cycle_thinking()
        self.preview.update(self.text)
        wait_for(lambda: 'expired' in self.preview.snapshot()[0])
        self.assertFalse(self.preview.ticket)
        self.assertNotIn('answer', self.preview.snapshot()[1])

    def test_explicit_thinking_only(self):
        base = terminal.request_body([], 'hello', True, 'short')
        self.assertTrue(live.Live.direct(base))
        for change in (dict(ga1a_thinking='auto'),dict(ga1a_thinking=512),
                       dict(model='qwen4-off'),dict(ga1a_thinking=None)):
            bad = dict(base, **change)
            self.assertFalse(live.Live.direct(bad))
            with self.assertRaises(ValueError):
                self.editor.payload(bad)
        self.assertEqual(self.editor.payload(dict(model='qwen4', messages=base['messages']))
                         ['reasoning_budget_tokens'], 512)
        with self.assertRaises(ValueError):
            self.editor.payload(dict(base, ga1a_thinking='full', max_tokens=1536))

    def test_switch_while_streaming_and_switch_back(self):
        p = self.preview
        p.direct = True
        self.model.finish.clear()
        p.update(self.text)
        wait_for(lambda: self.model.budgets == [0])
        p.cycle_thinking()
        p.cycle_thinking()
        p.update(self.text + ' revised')
        self.model.finish.set()
        wait_for(lambda: 'Reply ready' in p.snapshot()[0])
        self.assertEqual(self.model.budgets[-1], 1536)
        self.assertEqual(p.text, self.text + ' revised')
        p.cycle_thinking()
        wait_for(lambda: p.snapshot()[0] == 'Reply ready')
        self.assertEqual(self.model.budgets[-1], 0)

    def test_fast_preview_cannot_bypass_checked_chat(self):
        self.preview.direct = True
        ticket = self.ready()
        self.send(ticket)
        self.assertEqual(self.model.calls, ['answer', 'plan', 'answer'])

    def test_edit_while_fast_answer_in_flight(self):
        self.preview.direct = True
        self.model.finish.clear()
        self.preview.update(self.text)
        wait_for(lambda: self.preview.ticket and self.model.calls)
        old = self.preview.ticket
        self.preview.update('Only red fruit.')
        self.model.finish.set()
        wait_for(lambda: 'ready' in self.preview.snapshot()[0])
        self.assertNotEqual(old, self.preview.ticket)
        self.direct('Only red fruit.', self.preview.submit('Only red fruit.'))
        self.assertEqual(self.model.calls, ['answer','answer'])
        self.assertEqual(len(self.engine.usage.recent()), 1)

    def test_fast_requires_a_plain_terminal_request(self):
        body = dict(messages=[dict(role='user',content='hi')], stream=True,
                    model='qwen4-off', ga1a_direct=True)
        self.assertTrue(live.Live.direct(body))
        for extra in (dict(model='qwen4'), dict(stream=False), dict(tools=[]),
                      dict(messages=[dict(role='system',content='role')]),
                      dict(messages=[dict(role='user',content=' <task>do it</task>')]),
                      dict(messages=[dict(role='user',content='/command')])):
            self.assertFalse(live.Live.direct(dict(body, **extra)))
