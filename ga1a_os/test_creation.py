"""Reviewed new files in a disposable workstation folder."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from ga1a_os import creation, desktop
from ga1a_os.workspace import Workspace


class Creation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.ws = Workspace(self.root)
        self.link = Mock(live=True, pending=None, page=None)
        self.app = desktop.Session(self.ws, self.link, Mock(), True)
        self.output = StringIO()
        capture = redirect_stdout(self.output)
        capture.__enter__()
        self.addCleanup(capture.__exit__, None, None, None)

    def test_routes(self):
        for end in ('save to the desktop (check you can do this first)',
                    'save it to this folder', 'put it in the working folder'):
            task = 'Create a HTML file of a sailboat. Make it detailed. ' + end
            self.assertEqual(self.app.intent(task), 'create')
            self.assertEqual(creation.target(task), 'sailboat.html')
        for task, expected in [('Create a Python script', 'main.py'),
                               ('Write a JavaScript file', 'script.js'),
                               ('Please create a CSS file called lake.css', 'lake.css'),
                               ('Create a new file named demo.ts', 'demo.ts'),
                               ('Create `Hello.py`', 'Hello.py')]:
            self.assertEqual(creation.target(task), expected)
        for task in ('Explain demo.py', 'Update index.html', 'Write a poem',
                     'Create a Python file but do not save it'):
            self.assertIsNone(creation.target(task))

    def test_create_and_follow_up(self):
        self.link.request.return_value = 'Here\n```html\n<html>Lake</html>\n```'
        with patch('builtins.input', return_value='y'):
            self.app.turn('Create an HTML file of a lake')
        self.assertEqual(self.link.request.call_args.args[0], 'create')
        self.assertEqual((self.root/'lake.html').read_text(), '<html>Lake</html>\n')
        self.assertEqual(self.app.project.focus, 'lake.html')
        self.assertIn('+ <html>Lake</html>', self.output.getvalue())
        self.app.save.assert_not_called()

    def test_ista_decline_then_save_as(self):
        self.app.model = 'ista32'
        self.app.thinking = 'quick'
        self.link.request.return_value = '```python\nprint(42)\n```'
        with patch('builtins.input', side_effect=['', 'y']):
            self.app.turn('Create demo.py')
            self.assertEqual(self.link.request.call_args.args[1][1], 'short')
            self.assertFalse((self.root/'demo.py').exists())
            self.app.turn('/save answer.py')
        self.assertEqual((self.root/'answer.py').read_text(), 'print(42)\n')
        self.link.request.assert_called_once()

    def test_chat_save_and_reset(self):
        self.link.request.return_value = 'Example\n```css\nh1 {}\n```'
        self.app.turn('Give me an example')
        with patch('builtins.input', return_value='yes'):
            self.app.turn('/save style.css')
        self.assertEqual((self.root/'style.css').read_text(), 'h1 {}\n')
        self.app.turn('/new')
        with self.assertRaises(ValueError):
            self.app.turn('/save another.css')

    def test_no_access_or_overwrite(self):
        (self.root/'demo.py').write_text('keep')
        (self.root/'link.py').symlink_to('demo.py')
        (self.root/'.gitignore').write_text('ignored.py')
        for name in ('../escape.py', '/tmp/a.py', 'sub/test.py', '.env', 'demo.py',
                     'link.py', 'ignored.py', 'secrets.txt', 'bad.exe'):
            with self.assertRaises(ValueError):
                self.app.turn('/save '+name)
        with self.assertRaises(ValueError):
            self.app.turn('Create demo.py')
        with patch('os.access', return_value=False), self.assertRaises(ValueError):
            self.app.turn('Create new.py')
        self.link.request.assert_not_called()
        self.app.turn('/untrust')
        with self.assertRaises(ValueError):
            self.app.turn('/save new.py')

    def test_recheck_after_approval(self):
        self.link.request.return_value = 'new'
        def race(_):
            (self.root/'message.txt').write_text('keep')
            return 'y'
        with patch('builtins.input', side_effect=race), self.assertRaises(ValueError):
            self.app.turn('Create message.txt')
        self.assertEqual((self.root/'message.txt').read_text(), 'keep')
        with self.assertRaises(ValueError):
            self.ws.create('x.txt', 'unapproved')

    def test_incomplete(self):
        for name, reply in [('x.html','<html>'), ('x.py','```py\nx='),
                            ('x.js','```js\na\n```\n```js\nb\n```')]:
            self.link.request.return_value = reply
            with self.assertRaises(ValueError):
                self.app.turn('Create '+name)
            self.assertFalse((self.root/name).exists())


class OriginalModel(unittest.TestCase):
    def test_isolated_creation(self):
        import json
        from io import BytesIO
        from ga1a_os import desktop_peer, terminal

        runtime = Mock()
        runtime.session.return_value = {'model_port': 8094}
        runtime.get.return_value = [dict(n_ctx=32768, is_processing=False)]
        def response(data):
            stream = BytesIO(data)
            stream.status = 200
            return stream

        with patch.object(desktop_peer, 'HTTPConnection') as http:
            conn = http.return_value
            conn.getresponse.side_effect = [
                response(b'{"input_tokens":100}'),
                response(b'data: {"choices":[{"delta":{"content":"hello"},"finish_reason":"stop"}]}\ndata: [DONE]\n'),
                response(b'{"input_tokens":30000}')]
            with redirect_stdout(StringIO()) as out:
                desktop_peer.qwen_file(runtime, terminal, 'task', 'short')
            self.assertEqual(out.getvalue(), 'hello\n')
            count, generate = conn.request.call_args_list
            self.assertEqual(count.args[1], '/v1/chat/completions/input_tokens')
            self.assertEqual(generate.args[1], '/v1/chat/completions')
            payload = json.loads(generate.args[2])
            self.assertEqual(payload['max_tokens'], 8704)
            self.assertEqual(payload['messages'], [{'role':'user','content':'task'}])
            with self.assertRaisesRegex(desktop_peer.SwitchError, 'Shorten'):
                desktop_peer.qwen_file(runtime, terminal, 'task', 'off')
            runtime.get.return_value[0]['is_processing'] = True
            with self.assertRaisesRegex(desktop_peer.SwitchError, 'idle'):
                desktop_peer.qwen_file(runtime, terminal, 'task', 'off')
            runtime.session.return_value['model_port'] = 18094
            with self.assertRaisesRegex(desktop_peer.SwitchError, 'Select'):
                desktop_peer.qwen_file(runtime, terminal, 'task', 'off')
            self.assertEqual(conn.request.call_count, 3)
