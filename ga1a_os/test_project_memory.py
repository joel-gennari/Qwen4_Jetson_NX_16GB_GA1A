"""Only explicit, local, reviewed reminders on disposable workstation projects."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from ga1a_os import project_memory as notes
from ga1a_os.folder_trust import Grant
from ga1a_os.project import Project, wants_edit
from ga1a_os.workspace import Workspace


class ProjectMemory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / 'site'
        self.root.mkdir()
        (self.root / 'index.html').write_text('<h1>Local text</h1>')
        env = patch.dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.infer = Mock()
        self.project = Project(Workspace(self.root), self.infer)
        self.output = StringIO()
        context = redirect_stdout(self.output)
        context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)

    def save(self, text='Check the header on mobile'):
        with patch('builtins.input', return_value='y'):
            notes.remember(self.project, text)
        return Grant(self.project.ws).marker(group='notes')

    def test_idle_and_cancel_create_nothing(self):
        notes.show(self.project)
        self.assertFalse(self.output.getvalue())
        self.assertIsNone(notes.resume(self.project))
        notes.forget(self.project)
        with patch('builtins.input', return_value=''):
            notes.remember(self.project, 'Review styles')
        self.assertFalse((self.home / '.local').exists())
        self.infer.assert_not_called()

    def test_reopen_uses_only_the_reviewed_request(self):
        note = 'Update index.html with a café heading.'
        self.project.history = [('Other request', 'Old answer'), (note, 'Private answer')]
        path = self.save('')
        self.assertEqual(path.read_bytes(), note.encode())
        self.assertNotIn(self.root, path.parents)
        if os.name == 'posix':
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
        reopened = Project(Workspace(self.root), self.infer)
        self.output.truncate(0)
        self.output.seek(0)
        notes.show(reopened)
        self.assertIn(note, self.output.getvalue())
        self.assertIn('/resume', self.output.getvalue())
        self.assertEqual(reopened.history, [])
        with patch('builtins.input', return_value=''):
            self.assertIsNone(notes.resume(reopened))
        with patch('builtins.input', return_value='yes'):
            question = notes.resume(reopened)
        self.assertIn(note, question)
        self.assertFalse(wants_edit(question))
        with patch('builtins.input', return_value='n'):
            reopened.turn(question)
        self.infer.assert_not_called()
        notes.forget(reopened)
        self.assertFalse(path.exists())
        self.assertIsNone(notes.resume(self.project))

    def test_separate_checkouts_and_replacements(self):
        path = self.save()
        self.root.rename(self.home / 'other')
        self.root.mkdir()
        self.assertIsNone(notes.resume(Project(Workspace(self.home / 'other'), self.infer)))
        self.assertIsNone(notes.resume(Project(Workspace(self.root), self.infer)))
        with self.assertRaises(ValueError):
            notes.show(self.project)
        self.assertTrue(path.exists())

    def test_revoked_permission_and_stale_approval(self):
        path = self.save()
        def revoke(prompt):
            self.project.ws.check_permission = Mock(side_effect=ValueError('revoked'))
            return 'y'
        with patch('builtins.input', side_effect=revoke), self.assertRaisesRegex(ValueError, 'revoked'):
            notes.remember(self.project, 'A revised note')
        self.assertEqual(path.read_text(), 'Check the header on mobile')
        self.project.ws.check_permission = None
        def replace(prompt):
            path.write_text('New note')
            return 'y'
        with patch('builtins.input', side_effect=replace), self.assertRaisesRegex(ValueError, 'changed'):
            notes.resume(self.project)

    def test_unsafe_notes_do_not_print_or_replace(self):
        path = self.save()
        for invalid in ['a\nsecond line', 'a\x1b[J', '\u202ereversed', 'ë'*257, '']:
            with self.assertRaises(ValueError):
                self.save(invalid)
        self.assertEqual(path.read_text(), 'Check the header on mobile')
        path.write_text('invalid\x1b[2J')
        with self.assertRaises(ValueError):
            notes.show(self.project)
        self.assertNotIn('\x1b[2J', self.output.getvalue())

    def test_keep_git_and_failed_writes_clean(self):
        path = self.save()
        with patch('os.replace', side_effect=OSError), self.assertRaises(OSError):
            self.save('New note')
        self.assertEqual(list(path.parent.iterdir()), [path])
        (self.home / '.git').mkdir()
        with self.assertRaisesRegex(ValueError, 'outside Git'):
            self.save('New note')
        self.assertEqual(path.read_text(), 'Check the header on mobile')

    @unittest.skipUnless(os.name == 'posix', 'POSIX permissions and links')
    def test_private_storage_only(self):
        path = self.save()
        path.chmod(0o644)
        with self.assertRaises(ValueError):
            notes.show(self.project)
        path.unlink()
        path.symlink_to(self.root / 'index.html')
        with self.assertRaises(ValueError):
            self.save()
        path.unlink()
        path.parent.rmdir()
        path.parent.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.save()
        self.assertEqual(list(self.root.iterdir()), [self.root / 'index.html'])
