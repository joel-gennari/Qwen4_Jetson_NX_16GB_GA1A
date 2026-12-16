"""One local, reviewed undo against a disposable workstation project."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from ga1a_os.project import Project
from ga1a_os.workspace import Workspace


class UndoTest(unittest.TestCase):
    source = b'\xef\xbb\xbfTitle\r\nFirst\r\n\r\n'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        env = patch.dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.root = self.home/'site'
        self.path = self.root/'notes/intro.md'
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(self.source)
        self.backups = self.home/'.local/state/ga1a-project/backups'
        self.ws = Workspace(self.root)
        self.infer = Mock()
        self.project = Project(self.ws,self.infer)
        self.out = StringIO()
        display = redirect_stdout(self.out)
        display.__enter__()
        self.addCleanup(display.__exit__, None, None, None)

    def save(self, old='First', new='Second', approval='y'):
        self.infer.return_value = f'EDIT notes/intro.md\n<<<<<<< SEARCH\n{old}\n=======\n{new}\n>>>>>>> REPLACE'
        with patch('builtins.input',side_effect=['y',approval]):
            self.project.turn('Update notes/intro.md')

    def test_review_restore_and_retain_backups(self):
        self.save()
        saved = self.path.read_bytes()
        self.assertIn('/undo',self.out.getvalue())
        with patch('builtins.input',return_value='') as answer:
            self.assertFalse(self.project.undo())
            self.assertIn('Undo the last change to notes/intro.md? [y/N]',answer.call_args.args[0])
        self.assertIn('-Second\n+First',self.out.getvalue())
        self.assertEqual(self.path.read_bytes(),saved)
        with patch('builtins.input',return_value='yes') as answer:
            self.assertTrue(self.project.undo())
            self.assertFalse(self.project.undo())
            answer.assert_called_once()
        self.assertEqual(self.path.read_bytes(),self.source)
        self.assertCountEqual([p.read_bytes() for p in self.backups.iterdir()],[saved,self.source])
        self.assertFalse(self.project.history)
        self.assertIsNone(self.project.focus)
        self.infer.assert_called_once()

    def test_latest_success_only_and_session_scope(self):
        self.save()
        previous = self.path.read_bytes()
        self.save('Second','Third')
        self.save('Third','Fourth',approval='n')
        self.project.reset()
        with patch('builtins.input',return_value='y') as answer:
            self.assertFalse(Project(Workspace(self.root),self.infer).undo())
            self.assertTrue(self.project.undo())
            self.assertFalse(self.project.undo())
            answer.assert_called_once()
        self.assertEqual(self.path.read_bytes(),previous)

    def test_changed_file_and_identical_replacement(self):
        self.save()
        replacement = self.root/'other.md'
        replacement.write_bytes(self.path.read_bytes())
        os.replace(replacement,self.path)
        with patch('builtins.input',side_effect=AssertionError), self.assertRaisesRegex(ValueError,'changed'):
            self.project.undo()
        self.assertIn(b'Second',self.path.read_bytes())

    def test_changed_during_approval(self):
        self.save()
        def modify(prompt):
            self.path.write_text('Owner edit')
            return 'y'
        with patch('builtins.input',side_effect=modify), self.assertRaisesRegex(ValueError,'changed'):
            self.project.undo()
        self.assertEqual(self.path.read_text(),'Owner edit')

    def test_revoke_and_decline(self):
        self.save()
        with self.assertRaises(ValueError):
            self.ws.undo(self.ws.undo_preview(),approved=False)
        def revoke(prompt):
            self.ws.check_permission = Mock(side_effect=ValueError('Access revoked'))
            return 'y'
        with patch('builtins.input',side_effect=revoke), self.assertRaisesRegex(ValueError,'revoked'):
            self.project.undo()
        self.assertIn(b'Second',self.path.read_bytes())

    def test_backup_changed_during_approval(self):
        self.save()
        backup, = self.backups.iterdir()
        def tamper(prompt):
            backup.write_bytes(b'Other contents')
            return 'y'
        with patch('builtins.input',side_effect=tamper), self.assertRaisesRegex(ValueError,'backup'):
            self.project.undo()
        backup.unlink()
        with self.assertRaisesRegex(ValueError,'backup'):
            self.project.undo()
        self.assertIn(b'Second',self.path.read_bytes())

    @unittest.skipUnless(os.name == 'posix', 'POSIX links')
    def test_link_substitution(self):
        self.save()
        outside = self.home/'unrelated.md'
        outside.write_bytes(self.source)
        backup, = self.backups.iterdir()
        backup.unlink()
        backup.symlink_to(outside)
        with self.assertRaisesRegex(ValueError,'backup'):
            self.project.undo()
        self.path.unlink()
        self.path.symlink_to(outside)
        with self.assertRaises(ValueError):
            self.project.undo()
        self.assertEqual(outside.read_bytes(),self.source)

    def test_ignore_change_and_replaced_project(self):
        self.save()
        (self.root/'.gitignore').write_text('notes/')
        with self.assertRaises(ValueError):
            self.project.undo()
        self.root.rename(self.home/'old')
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b'New project')
        with self.assertRaisesRegex(ValueError,'folder changed'):
            self.project.undo()
        self.assertEqual(self.path.read_bytes(),b'New project')
