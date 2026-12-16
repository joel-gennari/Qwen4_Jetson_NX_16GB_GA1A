"""Exercise the terminal with synthetic responses only."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from unittest.mock import patch, Mock
import os
from pathlib import Path
import unittest

from ga1a_os import terminal


def event(content='', stop=None):
    row = dict(choices=[dict(delta=dict(content=content, reasoning_content='hidden'), finish_reason=stop)])
    return b'data: ' + json.dumps(row).encode() + b'\n'


class TerminalTests(unittest.TestCase):
    def test_help_and_about_are_local(self):
        runtime = Mock()
        output = StringIO()
        output.isatty = lambda: True
        with patch.dict(os.environ, TERM='dumb'), patch.object(terminal.sys.stdin,'isatty',return_value=True), \
                patch.object(terminal,'status'), patch.object(terminal,'welcome'), patch('ga1a_os.updates.Notices'), \
                patch('builtins.input',side_effect=['/help','/about','/exit']), redirect_stdout(output):
            terminal.main(runtime)
        runtime.session.assert_not_called()
        for item in ('/help', '/about', 'Ctrl-T', '/live off', '5.51', 'ga1a ask', 'Cline'):
            self.assertIn(item,output.getvalue())

    def test_ask_submits_one_plain_message(self):
        stdin = Mock(buffer=BytesIO(b'One\ntwo\n'))
        stdin.isatty.return_value = False
        output = StringIO()
        rows = [event('blue\x1b'),event(' sky','stop'),b'data: [DONE]']
        with patch.object(terminal.sys,'stdin',stdin), redirect_stdout(output), \
                patch.object(terminal,'request',return_value=rows) as transport:
            terminal.ask(Mock())
        self.assertEqual(output.getvalue(),'blue sky\n')
        transport.assert_called_once()
        self.assertEqual(transport.call_args.args[2],dict(model='qwen4-off',stream=True,
                         ga1a_direct=True,messages=[dict(role='user',content='One\ntwo')]))

    def test_ask_rejects_non_text_and_incomplete_output(self):
        with patch.object(terminal.sys,'stdin') as stdin, patch.object(terminal,'request') as transport, \
                redirect_stdout(StringIO()) as output:
            stdin.isatty.return_value = False
            for data in (b'',b'\xff',b'/update',b' <task>do it',b'x'*65537,b'a\0b'):
                stdin.buffer = BytesIO(data)
                with self.assertRaises(SystemExit):
                    terminal.ask(Mock())
            transport.assert_not_called()
            stdin.buffer = BytesIO(b'hello')
            transport.return_value = [event('partial','length'),b'data: [DONE]']
            with self.assertRaises(SystemExit):
                terminal.ask(Mock())
            self.assertEqual(output.getvalue(),'')

    def test_stream_retains_only_visible_complete_turns(self):
        history, output = [], StringIO()
        rows = [event('blue'), event(' sky\x1b]52;c;payload\x07\r\u202e'), event(stop='stop'), b'data: [DONE]']
        with patch.object(terminal, 'request', return_value=rows) as request, redirect_stdout(output):
            terminal.answer({}, history, 'colour')
            self.assertEqual(request.call_args.args[2]['messages'], [dict(role='user', content='colour')])
        self.assertIn('blue sky', output.getvalue())
        for token in ('hidden', '\x1b', '\x07', '\r', '\u202e'):
            self.assertNotIn(token, output.getvalue())
            self.assertNotIn(token, history[1]['content'])
        self.assertEqual([m['role'] for m in history], ['user', 'assistant'])

    def test_chat_default_one_turn_override_and_pending_decision(self):
        commands = iter(['/think full', 'one', 'two', '/think off', 'three', 'four',
                         '/think full', 'Confirm proposal', 'five', '/exit'])
        sent = []
        def read(preview):
            command = next(commands)
            if command in ('one', 'four'):
                preview.cycle_thinking()
            return command

        def answer(info, history, prompt, *, thinking, **kwargs):
            sent.append((prompt, thinking, len(history)))
            reply = 'GA1A decision fixture' if prompt == 'four' else 'ok'
            history.extend([dict(role='user',content=prompt),dict(role='assistant',content=reply)])

        with patch.dict(os.environ, TERM='xterm'), patch.object(terminal,'status'), \
                patch.object(terminal.sys.stdin,'isatty',return_value=True), \
                patch.object(terminal.sys,'stdout',Mock(encoding='utf-8',isatty=lambda:True)), \
                patch.object(Path,'is_file',lambda p:p.name=='live-typing'), \
                patch('ga1a_os.composer.read_prompt',side_effect=read), \
                patch.object(terminal,'answer',side_effect=answer):
            terminal.main(Mock())
        self.assertEqual(sent, [('one','off',0),('two','full',2),('three','off',4),('four','short',6),
                                ('Confirm proposal','short',8),('five','full',10)])

    def test_no_automatic_retry_or_partial_history(self):
        for rows in ([event('answer')], [event('cut', 'length'), b'data: [DONE]'],
                     [b'data: {"error":"secret"}'], [event('partial','stop')]):
            history = []
            with patch.object(terminal, 'request', return_value=rows) as request, redirect_stdout(StringIO()):
                with self.assertRaises(terminal.Unavailable):
                    terminal.answer({}, history, 'prompt')
                self.assertEqual(history, [])
                request.assert_called_once()

    def test_refuse_trial_and_noninteractive_use(self):
        with self.assertRaises(terminal.Unavailable):
            list(terminal.request({'model_port':18094}, '/models'))
        with patch.object(terminal.sys.stdin, 'isatty', return_value=False), self.assertRaises(SystemExit):
            terminal.main(None)

    def test_sleeping_status_never_requests_generation(self):
        from unittest.mock import Mock
        runtime = Mock()
        runtime.session.return_value = {'model_port':8094}
        runtime.get.return_value = dict(is_sleeping=True, default_generation_settings=dict(n_ctx=32768))
        output = StringIO()
        with patch.object(terminal, 'request', return_value=[b'{"data":[{"id":"qwen4-off"}]}']) as request, \
                redirect_stdout(output):
            terminal.status(runtime)
        self.assertIn('Sleeping', output.getvalue())
        request.assert_called_once_with({'model_port':8094}, '/models')
        runtime.get.assert_called_once_with(8094, 'props')
