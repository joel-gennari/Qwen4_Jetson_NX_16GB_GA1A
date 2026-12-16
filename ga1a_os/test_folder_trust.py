"""Local trust decisions, using disposable homes and no network services."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from ga1a_os import desktop, folder_trust
from ga1a_os.workspace import Workspace


class FolderTrust(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home/'Desktop'/'Test Site'
        self.root.mkdir(parents=True)
        (self.root/'index.html').write_text('test site')
        (self.root/'AGENTS.md').write_text('project instructions')
        env = patch.dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.out = StringIO()
        context = redirect_stdout(self.out)
        context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        self.link = Mock(live=True, page=None, pending=None)
        self.link.read.return_value = (None,None)

    def launch(self, *answers, path=None, chat_only=False):
        with patch('builtins.input', side_effect=answers) as ask:
            ws, grant, reason = folder_trust.choose(path or self.root, chat_only=chat_only)
            self.assertEqual(ask.call_count,len(answers))
        return desktop.Session(ws,self.link,Mock(),True,grant=grant,reason=reason)

    def test_home_and_protected_folders(self):
        for path in ("Documents","Downloads",".ssh/nested"):
            (self.home/path).mkdir(parents=True)
        for folder in (self.home, self.home.parent, Path(self.home.anchor), self.home/'Desktop',
                       self.home/'Documents', self.home/'Downloads', self.home/'.ssh'/'nested'):
            self.assertIsNone(self.launch(path=folder).project)
        app = self.launch(path=self.home)
        draft = desktop.Draft(app)
        draft.update('what files are in this folder?')
        title, lines = draft.snapshot()
        self.assertEqual(title,'Chat only')
        self.assertIn('home folder',' '.join(lines))
        app.turn(draft.text,draft)
        self.assertIn('Run ga1a inside a project folder',self.out.getvalue())
        self.link.send.assert_not_called()
        self.link.request.assert_not_called()

    def test_chat_only_is_local_for_file_requests(self):
        with patch.object(Workspace, '_directory', side_effect=AssertionError):
            app = self.launch('invalid','')
            for q in ('/files','/open index.html','/find test','/project search','Can you edit my files?',
                      'What files are in this folder?', 'Update AGENTS.md'):
                app.turn(q)
            self.link.request.assert_not_called()
        app.turn('/new')
        app.turn('/status')
        app.turn('Write a poem')
        self.link.request.assert_called_with('chat',['Write a poem',True,'off'])
        self.assertIn('Chat only',self.out.getvalue())
        self.assertFalse((self.home/'.local').exists())

    def test_session_only(self):
        app = self.launch('2')
        app.status()
        app.turn('/files')
        self.assertIn('This session only',self.out.getvalue())
        self.assertIn('index.html',self.out.getvalue())
        self.assertFalse((self.home/'.local').exists())
        app.turn('/untrust')
        self.assertIsNone(app.project)
        self.assertIsNone(self.launch('3').project)

    def test_trust_and_forget(self):
        app = self.launch('1')
        app.status()
        self.assertIn('Trusted',self.out.getvalue())
        self.assertIn('Ask before sharing or saving',self.out.getvalue())
        marker = app.grant.marker()
        self.assertNotIn(self.root,marker.parents)
        self.assertEqual(marker.read_bytes(),b'')
        if os.name == 'posix':
            self.assertEqual(marker.stat().st_mode & 0o777,0o600)
        second = self.launch()
        self.assertIsNotNone(second.project)
        self.assertIsNone(self.launch(chat_only=True).project)
        second.turn('/untrust')
        self.assertFalse(marker.exists())
        with self.assertRaisesRegex(ValueError,'Chat only'):
            app.turn('/files')
        self.assertIsNone(app.project)
        self.assertIsNone(self.launch('').project)

    def test_revoke_during_approval(self):
        app = self.launch('1')
        second = self.launch()
        def approve(prompt):
            second.turn('/untrust')
            return 'y'
        with patch('builtins.input',side_effect=approve), self.assertRaisesRegex(ValueError,'Chat only'):
            app.turn('Update AGENTS.md')
        self.link.request.assert_not_called()

    def test_replacement_and_children_do_not_inherit(self):
        app = self.launch('1')
        nested = self.root/'sub'
        nested.mkdir()
        self.assertIsNone(self.launch('',path=nested).project)
        self.root.rename(self.home/'original')
        self.root.mkdir()
        self.assertIsNone(self.launch('3').project)
        self.assertIsNone(self.launch('3',path=self.home/'original').project)
        app.turn('/untrust')
        self.root.rmdir()
        (self.home/'original').rename(self.root)
        self.assertIsNone(self.launch('').project)

    def test_record_integrity(self):
        app = self.launch('1')
        marker = app.grant.marker()
        marker.write_bytes(b'invalid')
        self.assertIsNone(self.launch().project)

    @unittest.skipUnless(os.name == 'posix', 'POSIX links')
    def test_untrusted_storage(self):
        (self.home/'.local').symlink_to(self.root, target_is_directory=True)
        self.assertIsNone(self.launch().project)
        self.assertFalse((self.root/'state').exists())
