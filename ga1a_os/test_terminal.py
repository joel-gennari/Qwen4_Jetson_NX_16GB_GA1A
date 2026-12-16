"""Exercise the terminal with synthetic responses only."""
from contextlib import redirect_stdout
from io import StringIO
import json
from unittest.mock import patch
import unittest

from ga1a_os import terminal


def event(content='', stop=None):
    row = dict(choices=[dict(delta=dict(content=content, reasoning_content='hidden'), finish_reason=stop)])
    return b'data: ' + json.dumps(row).encode() + b'\n'


class TerminalTests(unittest.TestCase):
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
