"""Disposable Git projects and a private temporary home. No inference or live sessions."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from chat import progress as store


TASK = dict(goal='Report the parcel code.', rules=['Keep the prefix “A-”.'],
            pending=False, verified='Read the file.', blockers='None', next_step='Check caller.',
            dependencies=['Read before changing.'], completed=['Read'],
            sources=[dict(path='label.txt', symbol='code')],
            failures=[dict(approach='Compare numbers', failure='Text', retry_if='Schema changes')],
            actions=[dict(step='Inspect label', status='done', check='Valid', recovery='Clean HEAD')])
LABEL = 'code=A-WINTER\n'


class Progress(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, HOME=str(self.home)))
        self.root = self.home / 'repo'
        self.root.mkdir()
        self.base = self.home / '.local/share/qwen4/progress'
        self.git('init', '-q')
        (self.root / 'label.txt').write_text(LABEL)
        (self.root / 'notes.txt').write_text('No changes')
        self.git('add', '.')
        self.git('commit', '-qm', 'Synthetic')

    def git(self, *args):
        env = dict(PATH=os.environ['PATH'], HOME=str(self.home), GIT_CONFIG_NOSYSTEM='1')
        return subprocess.check_output(['git', '-c', 'user.name=Test', '-c',
                                        'user.email=test@example.org', *args],
                                       cwd=self.root, env=env, stderr=subprocess.DEVNULL)

    def call(self, action, data=None, *, replace=None):
        return store.progress(self.root, 'parcel', action, data, replace=replace)

    def test_recover_reviewed_fields_without_source_bodies(self):
        before = self.git('status', '--porcelain')
        self.assertEqual(self.call('save', TASK), dict(generation=1))
        self.assertEqual(self.call('resume')['task'], TASK)
        record, = self.base.iterdir()
        self.assertEqual(self.base.stat().st_mode & 0o777, 0o700)
        self.assertEqual(record.stat().st_mode & 0o777, 0o600)
        self.assertNotIn('WINTER', record.read_text())
        self.assertEqual(self.call('show')['workspace']['sources']['label.txt'],
                         sha256(LABEL.encode()).hexdigest())
        self.assertEqual(before, self.git('status', '--porcelain'))
        out = self.call('handoff', dict(current={'label.txt': 'A-WINTER'}, pending=False))
        self.assertEqual(out['goal'], TASK['goal'])
        self.assertEqual(out['rules'], TASK['rules'])
        self.assertNotIn('actions', out)
        self.assertNotIn('failures', out)

    def test_atomic_write_and_stale_writers(self):
        self.call('save', TASK)
        newer = dict(TASK, rules=TASK['rules']+['Keep case.'])
        with patch.object(os, 'replace', side_effect=OSError('write failure')), self.assertRaises(OSError):
            self.call('save', newer, replace=1)
        self.assertEqual(self.call('resume')['task'], TASK)
        self.assertEqual(len(list(self.base.iterdir())), 1)
        self.assertEqual(self.call('save', newer, replace=1)['generation'], 2)
        for action in ('save', 'forget'):
            for generation in (None, 1):
                with self.assertRaises(ValueError):
                    self.call(action, TASK, replace=generation)
        for task in (TASK, dict(newer, goal='Different task')):
            with self.assertRaises(ValueError):
                self.call('save', task, replace=2)
        self.assertEqual(self.call('resume')['task'], newer)

    def test_changed_dirty_files_and_untracked_work(self):
        path = self.root / 'notes.txt'
        path.write_text('FIRST')
        status = self.git('status', '--porcelain')
        self.call('save', TASK)
        stamp = path.stat()
        path.write_text('OTHER')
        os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        self.assertEqual(status, self.git('status', '--porcelain'))
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.call('resume')
        self.assertFalse(self.call('show')['checked'])
        self.call('save', TASK, replace=1)
        (self.root / 'later').write_text('new')
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.call('resume')

    def test_staged_change_branch_and_revision(self):
        (self.root / 'notes.txt').write_text('changed')
        self.call('save', TASK)
        self.git('add', 'notes.txt')
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.call('resume')
        self.call('save', TASK, replace=1)
        self.git('checkout', '-qb', 'another')
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.call('resume')
        self.call('save', TASK, replace=2)
        self.git('commit', '-qm', 'Revision')
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.call('resume')

    def test_git_change_during_scan(self):
        self.call('save', TASK)
        original = store._file

        def change_ref(*args):
            value = original(*args)
            if args[1] == 'label.txt':
                self.git('commit', '-qm', 'Concurrent change', '--allow-empty')
            return value

        with patch.object(store, '_file', side_effect=change_ref), self.assertRaisesRegex(
                ValueError, 'during inspection'):
            self.call('resume')

    def test_source_edited_after_read_while_scanning_another_file(self):
        self.call('save', TASK)
        original = store._file
        source = self.root / 'label.txt'

        def edit_later(root, name, approved, excerpt):
            if name == 'notes.txt':
                source.write_text('code=A-SUMMER\n')
            return original(root, name, approved, excerpt)

        evidence = dict(current={'label.txt': LABEL}, pending=False)
        with patch.object(store, '_file', side_effect=edit_later), self.assertRaisesRegex(
                ValueError, 'changed during inspection'):
            self.call('handoff', evidence)
        self.assertEqual(source.read_text(), 'code=A-SUMMER\n')
        self.assertEqual(self.call('show')['generation'], 1)

    def test_edit_during_final_git_check_cannot_publish_or_resume(self):
        self.call('save', TASK)
        original = store._inventory
        for action in ('save', 'resume'):
            calls = 0

            def change_after_walk(root):
                nonlocal calls
                calls += 1
                if calls == 2:
                    (root / 'notes.txt').write_text(action)
                return original(root)

            with patch.object(store, '_inventory', side_effect=change_after_walk), self.assertRaisesRegex(
                    ValueError, 'changed during inspection'):
                self.call(action, TASK, replace=1 if action == 'save' else None)
            self.assertEqual(self.call('show')['generation'], 1)

    def test_source_replaced_during_read(self):
        self.call('save', TASK)
        source = self.root / 'label.txt'
        original = os.fdopen

        def change_path(fd, mode, **kwargs):
            stream = original(fd, mode, **kwargs)
            if mode == 'rb':
                source.unlink()
                source.write_text('code=A-SUMMER\n')
            return stream

        with patch.object(os, 'fdopen', side_effect=change_path), self.assertRaisesRegex(
                ValueError, 'during inspection'):
            self.call('resume')

    def test_move_or_replace_checkout(self):
        self.call('save', TASK)
        moved = self.root.rename(self.home / 'elsewhere')
        with self.assertRaisesRegex(ValueError, 'No checkpoint'):
            store.progress(moved, 'parcel', 'show')
        self.root.mkdir()
        self.git('clone', '-q', str(moved), '.')
        with self.assertRaisesRegex(ValueError, 'No checkpoint'):
            self.call('show')

    def test_sources_and_approved_excerpts(self):
        other = self.home / 'other.txt'
        other.write_text('Outside')
        (self.root / 'alias').symlink_to(other)
        self.git('add', 'alias')
        for path in ('../other.txt', str(other), 'alias', 'missing', '.git/HEAD', 'a/../label.txt'):
            with self.assertRaises(ValueError):
                self.call('save', dict(TASK, sources=[dict(path=path, symbol='code')]))
        self.call('save', TASK)
        for values in ({}, {'label.txt': 'wrong'}, {'notes.txt': 'No changes'}):
            with self.assertRaises(ValueError):
                self.call('handoff', dict(current=values, pending=False))
        for pending in (True, None, 0):
            with self.assertRaises(ValueError):
                self.call('handoff', dict(current={'label.txt': LABEL}, pending=pending))
        (self.root / 'label.txt').write_text('Changed')
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.call('handoff', dict(current={'label.txt': 'Changed'}, pending=False))

    def test_refuse_sensitive_or_invalid_records(self):
        for extra in (dict(pending=True), dict(pending=0), dict(rules='abc'), dict(messages=[]),
                      dict(draft='abc'), dict(verified='<think>hidden'),
                      dict(rules=['password='+'unsafe']), dict(actions=[dict(log='raw')])):
            with self.assertRaises(ValueError):
                self.call('save', dict(TASK, **extra))
        for bad in ('../unsafe', 'two names', ''):
            with self.assertRaises(ValueError):
                store.progress(self.root, bad, 'save', TASK)
        with patch.dict(os.environ, GA1A_KEY='fixture-opaque'), self.assertRaises(ValueError) as error:
            self.call('save', dict(TASK, verified='No fixture-opaque here.'))
        self.assertNotIn('fixture-opaque', str(error.exception))
        self.assertFalse(list(self.base.glob('*.json')))

    def test_retention_and_cleanup(self):
        self.call('save', TASK)
        with self.assertRaises(ValueError):
            self.call('save', dict(TASK, verified='x'*store.MAX_RECORD), replace=1)
        with patch.object(store, 'MAX_TASKS', 1):
            with self.assertRaisesRegex(ValueError, 'limit'):
                store.progress(self.root, 'other', 'save', TASK)
            self.call('save', TASK, replace=1)
            self.call('forget', replace=2)
            self.assertFalse(list(self.base.iterdir()))
            store.progress(self.root, 'other', 'save', TASK)

    def test_invalid_store_and_corruption_fail_closed(self):
        self.call('save', TASK)
        path, = self.base.glob('*.json')
        content = json.loads(path.read_text())
        content['task']['verified'] = 'Tampered'
        path.write_text(json.dumps(content))
        with self.assertRaisesRegex(ValueError, 'damaged'):
            self.call('resume')
        path.chmod(0o644)
        with self.assertRaises(PermissionError):
            self.call('show')
        path.unlink()
        path.symlink_to(self.root / 'notes.txt')
        with self.assertRaises(ValueError):
            self.call('save', TASK)

    def test_no_storage_inside_a_checkout(self):
        with patch.dict(os.environ, HOME=str(self.root)), self.assertRaises(ValueError):
            self.call('save', TASK)
        self.assertFalse((self.root / '.local').exists())
