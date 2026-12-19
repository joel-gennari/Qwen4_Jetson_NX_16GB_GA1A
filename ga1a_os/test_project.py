"""Workstation portal tests use synthetic files and an in-memory Jetson."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

from ga1a_os.project import Project, gather, named_files, parse_patch, excerpt, prompt_for
from tools.install_desktop import install
from ga1a_os.workspace import Workspace


def edit(path, old, new):
    return f'EDIT {path}\n<<<<<<< SEARCH\n{old}\n=======\n{new}\n>>>>>>> REPLACE'


class Portal(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        home = Path(d.name).resolve()
        ctx = patch.dict(os.environ, HOME=str(home), USERPROFILE=str(home))
        ctx.start()
        self.addCleanup(ctx.stop)
        self.root = home/'a site'
        (self.root/'src/ui').mkdir(parents=True)
        (self.root/'AGENTS.md').write_bytes(b'Use simple names.\r\n')
        (self.root/'index.html').write_text('<script src="./src/app.js"></script>')
        (self.root/'src/app.js').write_text('import "./ui/main.css";')
        (self.root/'src/ui/main.css').write_text('.reset { display:none; }')
        (self.root/'.env').write_text('DO_NOT_SHARE')
        self.ws = Workspace(self.root)
        self.remote = Mock()
        self.chat = Project(self.ws, self.remote)
        self.out = StringIO()

    def turn(self, question, *inputs):
        with patch('builtins.input',side_effect=inputs), redirect_stdout(self.out):
            self.chat.turn(question)

    def test_investigate(self):
        self.remote.return_value = 'See src/ui/main.css:1.\x1b[2J'
        self.turn('Why is the reset button hidden?', 'v', 'yes')
        prompt, = self.remote.call_args.args
        self.assertIn('display:none',prompt)
        self.assertNotIn('DO_NOT_SHARE',prompt)
        self.assertNotIn(str(self.root),prompt)
        self.assertNotIn('\x1b',self.out.getvalue())
        self.assertIn('main.css', self.out.getvalue())
        self.assertNotIn('Propose exactly one edit',prompt)
        self.chat.reset()
        self.assertFalse(self.chat.history)

    def test_references_and_case(self):
        names = self.ws.files()
        self.assertEqual(named_files(names,'Please change agents.md.'),['AGENTS.md'])
        self.assertEqual(named_files(names,'Change the main HTML file'),['index.html'])
        self.assertEqual([part.file.name for part in gather(self.ws,names,'Trace index.html')],
                         ['index.html','AGENTS.md','src/app.js','src/ui/main.css'])

    def test_only_requested_edit_context(self):
        files = gather(self.ws,self.ws.files(),'Update ./index.html')
        self.assertEqual([x.file.name for x in files], ['index.html', 'AGENTS.md'])
        self.remote.return_value = edit('AGENTS.md','simple','unexpected')
        self.turn('Please explain AGENTS.md and do not change anything.', 'y')
        self.assertIn('read-only investigation',self.remote.call_args.args[0])
        self.assertEqual(self.ws.read('AGENTS.md').text,'Use simple names.\n')

    def test_current_directory_and_late_edit(self):
        (self.root/'src/AGENTS.md').write_text('Nested instructions')
        names = self.ws.files()
        self.assertEqual(named_files(names,'Update the current agents.md'), ['AGENTS.md'])
        self.assertEqual(named_files(names,'Update src/AGENTS.md'), ['src/AGENTS.md'])
        path = self.root/'large.css'
        path.write_text('.row { color: red; }\n'*900+'.resetToggle { display: none; }')
        self.remote.return_value = edit('large.css', 'display: none', 'display: block')
        self.turn('Change resetToggle visibility in large.css', 'y', 'y')
        self.assertIn('resetToggle', self.remote.call_args.args[0])
        self.assertNotIn('Nested instructions',self.remote.call_args.args[0])
        self.assertTrue(path.read_text().endswith('.resetToggle { display: block; }'))

    def test_excerpts_and_preview(self):
        (self.root/'big.txt').write_text('another line\n'*500+'target line\n')
        part = excerpt(self.ws.read('big.txt'),501,80)
        self.assertLessEqual(len(part.text.encode()),80)
        self.assertIn('target line',part.text)
        with self.assertRaises(ValueError):
            parse_patch(edit('big.txt','another line','incorrect'),[part])
        self.turn('Change AGENTS.md','v','n')
        self.remote.assert_not_called()

    def test_approved_long_edits_can_keep_the_file_first(self):
        (self.root/'sample.py').write_text('rate = 2\n' + '# near the end\n'*320)
        question = 'Update sample.py'
        parts = gather(self.ws,self.ws.files(),question)
        previous = [('earlier','answer')]
        args = question,parts,previous,True
        old = prompt_for(*args)
        new = prompt_for(*args,files_first=True)
        self.assertLess(old.index('Previous conversation'),old.index('Current file'))
        self.assertLess(new.index('Current file'),new.index('Previous conversation'))
        self.assertCountEqual(old.splitlines(),new.splitlines())
        self.assertTrue(new.endswith('User request: '+question))
        for files, editing in [(parts,False),(parts[1:],True)]:
            args = question,files,previous,editing
            self.assertEqual(prompt_for(*args),prompt_for(*args,files_first=True))
        self.chat.history = previous
        with patch('builtins.input',return_value='n'), redirect_stdout(self.out):
            self.chat.turn(question,files_first=True)
        self.remote.assert_not_called()

    def test_approval(self):
        self.remote.return_value = edit('AGENTS.md','simple','short')
        self.turn('Update agents.md','y','n')
        self.assertEqual((self.root/'AGENTS.md').read_bytes(),b'Use simple names.\r\n')
        self.turn('Update agents.md','y','yes')
        self.assertEqual((self.root/'AGENTS.md').read_bytes(),b'Use short names.\r\n')
        self.assertIn('+Use short names.',self.out.getvalue())
        self.assertIn('backed up',self.out.getvalue())

    def test_stale(self):
        def change(prompt):
            (self.root/'AGENTS.md').write_text('New version')
            return edit('AGENTS.md','simple','short')
        self.remote.side_effect = change
        with self.assertRaises(ValueError):
            self.turn('Change AGENTS.md','y')
        self.assertEqual((self.root/'AGENTS.md').read_text(),'New version')

    def test_no_side_effects(self):
        for reply in ['READ ../outside.txt', 'READ .env', edit('AGENTS.md','simple','short'),
                      edit('index.html','not in the file','wrong'), 'EDIT index.html\n<<<<<<< SEARCH\nx']:
            self.remote.return_value = reply
            with self.assertRaises(ValueError):
                self.turn('Update index.html','y')
        self.remote.return_value = edit('AGENTS.md','simple','wrong')
        self.turn('Why are names simple in AGENTS.md?', 'y')
        self.assertEqual(self.ws.read('AGENTS.md').text,'Use simple names.\n')

    def test_pulls(self):
        (self.root/'other.js').write_text('function uniqueMarker() {}')
        for pull in ['SEARCH uniqueMarker','READ other.js']:
            self.remote.reset_mock()
            self.chat.reset()
            self.remote.side_effect = [pull,'Found it.']
            self.turn('Read AGENTS.md','y','y')
            self.assertNotIn('uniqueMarker',self.remote.call_args_list[0].args[0])
            self.assertIn('uniqueMarker',self.remote.call_args_list[1].args[0])
            self.chat.reset()
            self.remote.side_effect = [pull]
            self.turn('Read AGENTS.md','y','n')
            self.assertFalse(self.chat.history)

    def test_installer(self):
        dest = self.root.parent/'bin'
        install(dest)
        install(dest,windows=True)
        with zipfile.ZipFile(dest/'ga1a') as z:
            self.assertEqual(set(z.namelist()),{'__main__.py','ga1a_os/__init__.py',
                                                'chat/__init__.py','chat/specialists.py','ga1a_os/harness.py', 'ga1a_os/ista_harness.py',
                                                'ga1a_os/doctor.py','ga1a_os/project_memory.py',
                                                'ga1a_os/moon.py','ga1a_os/moon_audio.py','ga1a_os/moon_pilot.py',
                                                'ga1a_os/project.py','ga1a_os/workspace.py','ga1a_os/creation.py',
                                                'ga1a_os/folder_trust.py','ga1a_os/desktop.py','ga1a_os/desktop_peer.py', 'ga1a_os/ista_session.py', 'ga1a_os/ista_preview.py',
                                                'ga1a_os/terminal.py','ga1a_os/composer.py',
                                                'ga1a_os/typing_preview.py','ga1a_os/running_sum.py'})
        self.assertIn('%*',(dest/'ga1a.cmd').read_text())
        (dest/'ga1a').write_bytes(b'other')
        with self.assertRaises(ValueError):
            install(dest)
        self.assertEqual((dest/'ga1a').read_bytes(),b'other')
