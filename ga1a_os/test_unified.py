"""A single terminal with a disposable workspace and scripted SSH peer."""
from contextlib import redirect_stdout
from io import StringIO, BytesIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from ga1a_os import desktop, desktop_peer, terminal
from ga1a_os.test_project import edit


class Unified(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        env = patch.dict(os.environ, HOME=str(home), USERPROFILE=str(home))
        env.start()
        self.addCleanup(env.stop)
        self.root = home/'site'
        self.root.mkdir()
        (self.root/'AGENTS.md').write_text('LOCAL ONLY')
        (self.root/'index.html').write_text('<p>Harbor</p>')
        self.ws = desktop.Workspace(self.root)
        self.link = Mock(live=True, pending=None, page=None)
        self.link.read.return_value = (None, None)
        self.app = desktop.Session(self.ws, self.link, Mock(), True)
        self.output = StringIO()
        out = redirect_stdout(self.output)
        out.__enter__()
        self.addCleanup(out.__exit__,None,None,None)

    def test_chat_without_directory_access_or_history_upload(self):
        with patch.object(self.ws,'files',side_effect=AssertionError), patch.object(
                self.ws,'search',side_effect=AssertionError), patch('builtins.input',side_effect=AssertionError):
            for q in ['hi', 'How are you?', 'testing', 'Write me a poem about the sea.',
                      'Make a tiny HTML sunset with a boat. Use one file.', 'Edit the poem to rhyme.']:
                self.app.project.history = [('question','LOCAL ONLY')]
                draft = desktop.Draft(self.app)
                draft.update(q)
                self.app.turn(q,draft)
                self.link.request.assert_called_with('chat',[q,True,'off'])
                self.assertNotIn('LOCAL ONLY',str(self.link.mock_calls))

    def test_local_capabilities_and_listing(self):
        for verb in ['see','edit']:
            self.app.turn(f'Can you {verb} the files in this folder?')
        self.assertEqual(self.output.getvalue().count('Yes.'),2)
        self.app.turn('What files are in this folder?')
        self.assertIn('AGENTS.md',self.output.getvalue())
        self.assertFalse(self.link.mock_calls)

    def test_route_and_back(self):
        d = desktop.Draft(self.app)
        d.update('I would like')
        d.update('Update AGENTS.md')
        self.link.send.assert_called_with('cancel')
        self.link.read.side_effect = [('frame',[1,'Reply ready',['obsolete']]),(None,None)]
        self.assertEqual(d.snapshot()[0],'Project')
        with patch('builtins.input',return_value='n'):
            self.app.turn(d.text,d)
        self.link.request.assert_not_called()
        self.link.request.return_value = edit('index.html','Harbor','Pier')
        with patch('builtins.input',side_effect=['y','y']):
            self.app.turn('Change the heading in the main HTML file.')
        self.assertEqual((self.root/'index.html').read_text(),'<p>Pier</p>')
        self.assertEqual(self.app.intent('Fix it'), 'project')
        self.app.turn('Write a poem.')
        self.link.request.assert_called_with('chat',['Write a poem.',True,'off'])
        self.assertEqual(self.app.intent('Change it'), 'chat')
        self.app.turn('/new')
        self.assertFalse(self.app.project.history)
        self.assertIsNone(self.app.project.focus)

    def test_preview_and_thinking(self):
        d = desktop.Draft(self.app)
        d.update('Hello')
        d.cycle_thinking()
        self.link.read.side_effect = [('frame',[1,'first',[]]),('frame',[2,'second',['new']]),(None,None)]
        self.assertEqual(d.snapshot(),('second',['new']))
        self.app.turn('Hello',d)
        self.link.request.assert_called_with('chat',['Hello',True,'short'])
        self.app.turn('Hello')
        self.link.request.assert_called_with('chat',['Hello',True,'off'])
        self.app.turn('/live checked')
        self.app.turn('One')
        self.link.request.assert_called_with('chat',['One',False,'off'])
        self.app.turn('/live off')
        self.assertFalse(self.app.live)
        self.app.turn('/live fast')
        self.assertTrue(self.app.live)
        self.link.pending = 'off'
        with self.assertRaises(ValueError):
            self.app.turn('Update AGENTS.md')
        self.assertEqual(desktop.route('Why is the reset button missing on the account page?'),'project')

    def test_wire(self):
        writer = BytesIO()
        rows = [['ready',True],['text','Hello'],['page',None],['done',None],
                ['error','Busy'],['done',None],['result','Exactly'],['done',None]]
        link = desktop.Link(writer,BytesIO(b''.join(json.dumps(r).encode()+b'\n' for r in rows)))
        link.request('chat',['Hey',True,'off'])
        self.assertIn('Hello',self.output.getvalue())
        with self.assertRaisesRegex(ValueError,'Busy'):
            link.request('project',['test','off'])
        self.assertEqual(link.request('project',['new','off']),'Exactly')
        with self.assertRaises(ConnectionError):
            link.read()
        self.assertNotIn('LOCAL ONLY', desktop.peer_command())

    def test_peer_keeps_file_work_out_of_live_history(self):
        runtime, previews, term = Mock(), Mock(), Mock()
        previews.Preview.return_value.thinking = 'off'
        previews.Preview.return_value.local_answer.return_value = None
        previews.Preview.return_value.submit.return_value = 'ticket'
        term.Unavailable = terminal.Unavailable
        term.html_page.return_value = None
        previous = []
        def answer(info,history,text,**options):
            previous.append((list(history), options.get('ticket')))
            history.append(dict(content=text))
            print('answer')
        term.answer.side_effect = answer
        events = [('draft',[1,'hello',True,'off']),('chat',['hello',True,'off']),
                  ('project',['private','off']),('chat',['again',True,'off']),('new',None),
                  ('chat',['last',True,'off'])]
        with patch.object(desktop_peer,'send') as emit:
            desktop_peer.run(events,runtime,term,previews,Mock())
            emit.assert_any_call('result','answer')
        self.assertEqual(previous,[([], 'ticket'),([],None),([dict(content='hello')],None),([],None)])
        previews.Preview.return_value.close.assert_called_once()

    def test_disposable_page_to_theme(self):
        (self.root/'index.html').write_text('<link rel="stylesheet" href="styles/main.css">')
        (self.root/'styles/themes').mkdir(parents=True)
        (self.root/'styles/main.css').write_text('@import "./themes/tide.css"; header { background: var(--banner); }')
        theme = self.root/'styles/themes/tide.css'
        original = ':root { --banner: #801122; --footer: #111111; }'
        theme.write_text(original)
        (self.root/'unused.css').write_text('body { color: red; }')
        (self.root/'.env').write_text('NEVER_SHARE')
        self.link.request.return_value = 'Which background and what colour?'
        with patch('builtins.input',return_value='y'):
            self.app.turn("I don’t like the color on this web page.")
        prompt = self.link.request.call_args.args[1][0]
        self.assertIn('styles/themes/tide.css',prompt)
        self.assertIn('styles/main.css',prompt)
        self.assertIn('index.html',prompt)
        self.assertIn('AGENTS.md',prompt)
        self.assertNotIn('unused.css',prompt)
        self.assertNotIn('NEVER_SHARE',prompt)
        self.link.request.return_value = edit('styles/themes/tide.css','#801122','#006060')
        for approve in ('', 'n', 'yes'):
            with patch('builtins.input',side_effect=['y',approve]) as inp:
                self.app.turn('The header background, #006060.')
            self.assertIn('Save this change to styles/themes/tide.css?', inp.call_args.args[0])
            self.assertEqual(theme.read_text(),original if approve!='yes' else original.replace('801122','006060'))
        self.assertEqual((self.root/'unused.css').read_text(),'body { color: red; }')

    def test_nonpreview_and_save(self):
        app = desktop.Session(self.ws, self.link, Mock(), False)
        self.assertFalse(app.live)
        app.turn('Hello')
        self.link.request.assert_called_with('chat',['Hello',False,'off'])
        self.link.page = '<html></html>'
        app.save.assert_not_called()
        app.turn('/save')
        app.save.assert_called_once()
        self.link.request.assert_called_once()
