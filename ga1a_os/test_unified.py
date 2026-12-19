"""A single terminal with a disposable workspace and scripted SSH peer."""
from contextlib import redirect_stdout
from io import StringIO, BytesIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from ga1a_os import desktop, desktop_peer, terminal, harness
from chat import specialists
from ga1a_os.test_project import edit
from ga1a_os.workspace import Workspace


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
        self.ws = Workspace(self.root)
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

    def test_explicit_prompts(self):
        for name, profile in {**specialists.COMMANDS, **harness.ALIASES}.items():
            question = 'Describe a pair of ducks.'
            text = '/'+name+' '+question
            draft = desktop.Draft(self.app)
            draft.update(text)
            op, payload = self.link.send.call_args.args
            self.assertEqual(op, 'draft')
            self.assertTrue(payload[1].endswith(question))
            self.assertIsNone(specialists.select(payload[1], format_hint=True))
            if profile:
                self.assertIn(specialists.PROFILES[profile][0], payload[1])
            else:
                self.assertNotIn('specialist guidance', payload[1])
            self.app.turn(text, draft)
            self.link.request.assert_called_with('chat', [*payload[1:], question])
        self.app.turn('Hello')
        self.link.request.assert_called_with('chat', ['Hello',True,'off'])

    def test_prompt_menu_and_live_off(self):
        draft = desktop.Draft(self.app)
        for text in ['/', '/prompts', '/code ', '/math /save']:
            draft.update(text)
            self.app.turn(text,draft)
        self.assertIn('/frontend',self.output.getvalue())
        self.app.save.assert_not_called()
        self.app.turn('/live off')
        draft = desktop.Draft(self.app)
        draft.update('/math 15% of 240')
        self.link.send.assert_not_called()
        self.link.request.assert_not_called()
        self.app.turn(draft.text, draft)
        self.assertIn('Mathematical reasoning',self.link.request.call_args.args[1][0])

    def test_prompt_change_and_folder_review(self):
        draft = desktop.Draft(self.app)
        draft.update('/math Count to ten')
        draft.update('/code Write a Python function')
        self.assertIn('Algorithmic reasoning',self.link.send.call_args.args[1][1])
        self.link.read.side_effect = [('frame',[1,'Reply ready',['stale']]),(None,None)]
        self.assertNotIn('stale',str(draft.snapshot()))
        draft.update('/code Update index.html')
        self.link.send.assert_called_with('cancel')
        with patch('builtins.input',return_value='n'):
            self.app.turn(draft.text,draft)
        self.link.request.assert_not_called()
        self.link.request.return_value = edit('index.html','Harbor','Dock')
        with patch('builtins.input',side_effect=['y','n']):
            self.app.turn(draft.text)
        self.assertIn('Algorithmic reasoning',self.link.request.call_args.args[1][0])
        self.assertEqual((self.root/'index.html').read_text(),'<p>Harbor</p>')

    def test_prompt_history_keeps_only_the_question(self):
        runtime, term = Mock(), Mock()
        term.Unavailable = terminal.Unavailable
        turns = []
        def answer(info, history, text, **kwargs):
            turns.append(list(history))
            history.extend([dict(role='user',content=text),dict(role='assistant',content='36')])
        term.answer.side_effect = answer
        events = [('chat',[harness.message('/math 15% of 240'),True,'off','15% of 240']),
                  ('chat',['Hi',True,'off'])]
        with patch.object(desktop_peer,'send'):
            desktop_peer.run(events,runtime,term,Mock(),Mock())
        self.assertEqual(turns[1][0],dict(role='user',content='15% of 240'))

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
        self.assertEqual(d.snapshot(),('Project · second',['new']))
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
        rows = [['ready',True],['text','Hello'],['result','<html>Hello</html>'],['done',None],
                ['error','Busy'],['done',None],['result','Exactly'],['done',None]]
        link = desktop.Link(writer,BytesIO(b''.join(json.dumps(r).encode()+b'\n' for r in rows)))
        self.assertEqual(link.request('chat',['Hey',True,'off']), '<html>Hello</html>')
        self.assertEqual(link.page, '<html>Hello</html>\n')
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

    def test_local_commands_and_read_only_resume(self):
        draft = desktop.Draft(self.app)
        for text in ['/remembe note', '/remember\tLocal task', '/Remember Local task', '/resume secret']:
            draft.update(text)
            with patch('builtins.input',return_value=''):
                self.app.turn(text,draft)
        self.link.request.assert_not_called()
        self.link.send.assert_not_called()
        with patch.object(desktop.doctor,'run') as check:
            self.app.turn('/doctor')
            check.assert_called_once_with(project='This session only')
        with patch('builtins.input',return_value='y'):
            self.app.turn('/remember Update index.html')
        app = desktop.Session(Workspace(self.root),self.link,Mock(),True)
        app.reminder()
        self.assertIn('Last time', self.output.getvalue())
        with patch('builtins.input',side_effect=['y','n']):
            app.turn('/resume')
        self.link.request.assert_not_called()
        self.link.request.return_value = edit('index.html','Harbor','Pier')
        with patch('builtins.input',side_effect=['y','y']):
            app.turn('/resume')
        self.assertIn('read-only investigation', self.link.request.call_args.args[1][0])
        self.assertEqual((self.root/'index.html').read_text(),'<p>Harbor</p>')
        app.turn('/forget')
        self.assertFalse(app.project.history)
        self.link.request.reset_mock()
        app.turn('/resume')
        app.turn('/undo')
        self.link.request.assert_not_called()

    def test_protected_commands(self):
        app = desktop.Session(None,self.link,Mock(),True)
        with patch('builtins.input',side_effect=AssertionError):
            for text in ('/undo','/forget','/resume','/remember note','/Remember\tprivate'):
                app.turn(text)
        self.link.request.assert_not_called()
        self.assertIn('Chat only', self.output.getvalue())

    def test_tor_profile(self):
        with self.assertRaisesRegex(ValueError,'TOR.md'):
            self.app.turn('/tor')
        (self.root/'TOR.md').write_text('# Tor\n- startup, launch: index.html\n')
        self.app.turn('/tor')
        self.assertEqual(self.app.intent('Explain startup'), 'project')
        self.assertFalse(self.link.mock_calls)
        (self.root/'helper.cpp').write_text('int extra = 1;')
        self.link.request.side_effect = ['READ helper.cpp','OK','OK']
        with patch('builtins.input',side_effect=AssertionError):
            self.app.turn('Explain startup')
            self.assertIn('int extra', self.link.request.call_args.args[1][0])
            self.app.turn('/tor Explain launch')
        sent = self.link.request.call_args.args[1][0]
        self.assertIn('Harbor',sent)
        self.assertIn('TOR.md',sent)
        self.app.turn('/tor off')
        self.assertFalse(self.app.tor)
        self.link.request.reset_mock()
        with patch('builtins.input',return_value='n') as ask:
            self.app.turn('/project Explain index.html')
        self.assertIn('Send these excerpts?', ask.call_args.args[0])
        self.link.request.assert_not_called()
        self.app.untrust()
        self.assertEqual(self.app.intent('/tor'), 'blocked')

    def test_tor_save_and_undo_still_require_approval(self):
        (self.root/'TOR.md').write_text('# Tor\n- startup: index.html\n')
        page = self.root/'index.html'
        self.link.request.return_value = edit('index.html','Harbor','Port')
        with patch('builtins.input',side_effect=['','y','']) as ask:
            self.app.turn('/tor Update index.html')
            self.assertEqual(page.read_text(),'<p>Harbor</p>')
            self.app.turn('Update index.html')
            self.assertEqual(page.read_text(),'<p>Port</p>')
            self.app.turn('/undo')
            self.assertEqual(page.read_text(),'<p>Port</p>')
        self.assertEqual([c.args[0].strip().split()[0] for c in ask.call_args_list],['Save','Save','Undo'])
        self.app.turn('/new')
        self.assertFalse(self.app.tor)

    def test_optional_ready(self):
        import subprocess
        with patch.object(desktop.doctor,'_check',side_effect=subprocess.TimeoutExpired('probe',1)):
            self.assertEqual(desktop.doctor.ready(),1)
        with patch.object(desktop.doctor,'_check',return_value=dict(ista=True, gateway=True,
                                                                   sleeping=False,context=32768)):
            self.assertEqual(desktop.doctor.ready(),0)
