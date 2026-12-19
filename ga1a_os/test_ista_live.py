"""Workstation startup and ISTA preview tests with no device or project access."""
from contextlib import contextmanager, redirect_stdout
from io import StringIO
import json
import socket
from threading import Event
import unittest
from unittest.mock import Mock, patch

from ga1a_os import desktop, desktop_peer, ista_harness, terminal
from ga1a_os.ista_preview import IstaPreview
from ga1a_os.ista_session import SwitchError


def event(text='', finish=None, **extra):
    choice = dict(delta=dict(content=text, **extra), finish_reason=finish)
    return b'data: ' + json.dumps(dict(choices=[choice])).encode() + b'\n'


class Drafts(unittest.TestCase):
    def setUp(self):
        self.model = Mock(terminal=terminal, pending_scope=None)
        self.model.child.poll.return_value = None
        self.history = [dict(role='user', content='Earlier')]
        self.data = ['question plus guidance', False, 'quick', 'question']

    def start(self, transport):
        self.model.transport.side_effect = transport
        preview = IstaPreview(self.model, self.history, self.data)
        self.addCleanup(preview.close)
        preview.due = 0
        preview.snapshot()
        return preview

    def test_completed_draft_and_exact_key(self):
        def stream(*args, **kwargs):
            yield event(reasoning_content='private')
            yield event('test')
            yield event(' answer', 'stop')
            yield b'data: [DONE]'
        draft = self.start(stream)
        draft.worker.join(2)
        self.assertEqual(draft.snapshot(), ('Quick · Reply ready', ['test answer']))
        self.assertFalse(draft.submit([], self.data))
        for idx, other in enumerate(['changed', True, 'deep', 'different']):
            data = self.data.copy()
            data[idx] = other
            self.assertFalse(draft.submit(self.history, data))
        self.assertFalse(draft.submit(self.history, self.data+['signature']))
        self.assertEqual(len(self.history), 1)
        with redirect_stdout(StringIO()) as printed:
            self.assertTrue(draft.submit(self.history, self.data))
        self.assertNotIn('private', printed.getvalue())
        self.assertEqual(self.history[-1]['content'], 'test answer')
        self.model.transport.assert_called_once()

    def test_cancel_interrupts_blocked_socket_without_history(self):
        connected = Event()
        def stream(*args, preview, **kwargs):
            left, right = socket.socketpair()
            with left, right:
                left.settimeout(3)
                preview.attach(left)
                connected.set()
                left.recv(1)
                yield event('stale', 'stop')
        draft = self.start(stream)
        self.assertTrue(connected.wait(2))
        draft.close()
        self.assertFalse(draft.worker.is_alive())
        self.assertFalse(draft.submit(self.history, self.data))
        self.assertEqual(len(self.history), 1)

    def test_incomplete_draft_never_commits(self):
        def stream(*args, **kwargs):
            yield event('truncated', 'length')
            yield b'data: [DONE]'
        draft = self.start(stream)
        draft.worker.join(2)
        with redirect_stdout(StringIO()):
            try:
                self.assertFalse(draft.submit(self.history, self.data))
            except SwitchError:
                pass
        self.assertEqual(len(self.history), 1)

    def test_submit_mid_stream_and_restore_original_question(self):
        first, proceed = Event(), Event()
        seen = []
        def stream(*args, **kwargs):
            yield event('First')
            first.set()
            if proceed.wait(3):
                yield event(' last', 'stop')
                yield b'data: [DONE]'
        self.model.transport.side_effect = stream
        def events():
            yield 'model','ista32'
            yield 'draft',[1,*self.data]
            yield None
            self.assertTrue(first.wait(2))
            yield None
            yield 'chat',self.data
            yield 'move',[0,0,0,0,0]
            yield 'chat',['again',False,'quick']
        def emit(k,v):
            if k=='text' and 'First' in v:
                proceed.set()
        def answer(history,*args):
            seen.extend(history)
            history.extend([dict(content='again'),dict(content='next')])
        self.model.answer.side_effect = answer
        @contextmanager
        def session(*args):
            yield lambda name:self.model
        with patch.object(desktop_peer, 'ista_session',session), patch.object(
                desktop_peer,'send',side_effect=emit) as sent, patch.object(
                desktop_peer,'ista_decide',return_value='J') as pilot, patch(
                'ga1a_os.ista_preview.time.monotonic',side_effect=[0,1]):
            desktop_peer.run(events(),Mock(),terminal,Mock(),Mock())
        pilot.assert_called_once_with(self.model,[0,0,0,0,0])
        sent.assert_any_call('result','J')
        self.model.transport.assert_called_once()
        self.assertEqual([t['content'] for t in seen], ['question','First last'])


class Launcher(unittest.TestCase):
    def test_default_fallback_and_explicit_original(self):
        for original,unavailable in [(False,False),(True,False),(False,True)]:
            link = Mock(live=True,pending=None)
            def request(op,data=None):
                if op=='model' and unavailable:
                    raise ValueError('busy')
                return data
            link.request.side_effect = request
            with patch.object(terminal,'welcome'), patch.object(desktop,'connection') as con, patch.object(
                    desktop.folder_trust,'choose',return_value=(None,None,'Chat only')), patch(
                    'builtins.input',return_value='/exit'), patch.dict(
                    'os.environ',TERM='dumb'), redirect_stdout(StringIO()) as out:
                con.return_value.__enter__.return_value = link
                desktop.main(Mock(),chat_only=True,original=original)
            ops = [c.args for c in link.request.call_args_list]
            if original:
                self.assertEqual(ops,[('status','off')])
            elif unavailable:
                self.assertIn('Keeping Qwen4',out.getvalue())
                self.assertEqual(ops,[('model','ista32'),('status','off')])
            else:
                self.assertEqual(ops,[('model','ista32'),('status','quick'),('model','qwen4')])

    def test_live_and_submission_match_with_quick_and_thinking(self):
        link = Mock(live=True,pending=None,paired=True)
        link.request.side_effect = lambda op,data=None:data
        app = desktop.Session(None,link,Mock(),True)
        with redirect_stdout(StringIO()):
            app.turn('/model ista32')
            for q in ('Name the capital of Japan. One word.', '/plain Tell me about Jupiter.',
                      'Implement a Python function. def add(x,y): return 0'):
                draft = desktop.Draft(app)
                draft.update(q)
                data = link.send.call_args.args[1][1:]
                app.turn(q,draft)
                link.request.assert_called_with('chat',data)
            self.assertEqual(data[2],'short')
            app.turn('/live off')
            link.send.reset_mock()
            desktop.Draft(app).update('Hello')
            link.send.assert_not_called()
            app.turn('/live fast')
            with patch('ga1a_os.moon.play') as play:
                app.turn('/play')
                play.assert_called_once_with(link=link)

    def test_slice_evidence_is_bounded(self):
        for text,part in [('Reply with just the last three characters of A-9123.', '123'),
                          ('Return only the first 2 digits of 0489.', '04')]:
            self.assertIn(': '+part+'.',ista_harness.quick_turn(text)[0])
        for text in ('Return only the last 4 digits of XX12.', 'Return only the last 2 digits of line 2.',
                     'Return only the first 3 characters of AB.', 'Explain the last two characters of ABC.'):
            self.assertFalse(ista_harness.slice_hint(text))
