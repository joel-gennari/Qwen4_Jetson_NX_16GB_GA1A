"""Offline release metadata, privacy, owner upgrade and rollback tests."""
from contextlib import redirect_stdout
import fcntl
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from ga1a_os import package, terminal, updates


class Home(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        env = patch.dict(os.environ, HOME=str(self.home), GA1A_LOCAL_API_KEY='fixture')
        env.start()
        self.addCleanup(env.stop)


class ReleaseTests(Home):
    def fetch(self, status, data=b''):
        with patch.object(updates, 'HTTPSConnection') as connection:
            client = connection.return_value
            response = client.getresponse.return_value.__enter__.return_value
            response.status = status
            response.read.return_value = data
            try:
                return updates.latest()
            finally:
                connection.assert_called_once_with('api.github.com', timeout=3)
                client.request.assert_called_once_with(
                    'GET', updates.REPOSITORY + '/releases/latest',
                    headers={'User-Agent': 'GA1A', 'Accept': 'application/vnd.github+json'})
                client.close.assert_called_once()

    def test_numeric_stable_tags_and_no_releases(self):
        self.assertIsNone(self.fetch(404))
        row = dict(tag_name='v1.10.0', draft=False, prerelease=False, body='private\x1b[2J')
        version = self.fetch(200, json.dumps(row).encode())
        with patch.object(updates, 'current', return_value='1.9.8'):
            self.assertIn('1.10.0 is available', updates.report(version))
            self.assertNotIn('private', updates.report(version))
            for tag in ('1.9.8', '1.8.20', None):
                self.assertFalse(updates.report(tag, quiet=True))
        for changes in (dict(draft=True), dict(prerelease=True), dict(tag_name='v1.2.3-beta'),
                        dict(tag_name='v1.00.0'), dict(tag_name='2.0.0\n'), dict(tag_name=None)):
            with self.assertRaises(ValueError):
                self.fetch(200, json.dumps(row | changes).encode())
        for status, data in [(200, b'{}'), (200, b'['), (200, b' ' * (updates.LIMIT+1)),
                             (302, b''), (403, b''), (500, b'')]:
            with self.assertRaises(ValueError):
                self.fetch(status, data)

    def test_no_consent_no_request_and_no_file(self):
        with patch.object(updates, 'latest') as lookup, redirect_stdout(StringIO()):
            with patch.object(threading.Thread, 'start') as start:
                notices = updates.Notices()
                start.assert_not_called()
            with patch.object(updates, 'github', return_value=dict(id=updates.REPOSITORY_ID,
                                                                  full_name='fixture/GA1A')) as request:
                self.assertTrue(notices.handle('/changelog'))
                request.assert_called_once_with(updates.REPOSITORY)
            self.assertFalse(notices.handle('/update now'))
            lookup.assert_not_called()
            self.assertFalse(updates.preference().exists())
        self.assertTrue(updates.numbers(updates.current()))

    def test_changelog_validates_repository_identity_and_link(self):
        for name in ('user/other/extra', 'other@site.invalid/repo', 'owner/name\n', None):
            with patch.object(updates, 'github', return_value=dict(id=updates.REPOSITORY_ID, full_name=name)):
                with self.assertRaises(ValueError):
                    updates.changelog()
        with patch.object(updates, 'github', return_value=dict(id=0, full_name='other/repo')):
            with self.assertRaises(ValueError):
                updates.changelog()

    def test_jetson_commands_stay_local(self):
        runtime = Mock()
        with patch.object(terminal, 'status'), patch.object(terminal.sys.stdin, 'isatty', return_value=True), \
                patch.object(terminal.sys, 'stdout', Mock(encoding='utf-8', isatty=lambda: True)), \
                patch.object(updates, 'changelog', return_value='fixture'), \
                patch.object(updates, 'latest', return_value=None) as lookup, \
                patch('builtins.input', side_effect=['/update on', '/update', '/changelog', '/update off', '/exit']):
            terminal.main(runtime)
        lookup.assert_called_once_with()
        runtime.session.assert_not_called()
        self.assertFalse(updates.preference().exists())

    def test_cache_throttles_success_and_failure_and_can_be_disabled(self):
        updates.setting(True)
        with patch.object(updates, 'latest', side_effect=['900.0.0', TimeoutError()]) as lookup:
            self.assertEqual(updates.daily(), '900.0.0')
            self.assertEqual(updates.daily(), '900.0.0')
            with redirect_stdout(StringIO()) as console:
                notices = updates.Notices()
                notices.show()
                notices.show()
            self.assertEqual(console.getvalue().count('900.0.0 is available'), 1)
            with patch.object(updates.time, 'time', return_value=updates.time.time() + updates.DAY):
                with self.assertRaises(TimeoutError):
                    updates.daily()
                self.assertIsNone(updates.daily())
            self.assertEqual(lookup.call_count, 2)
        updates.setting(False)
        self.assertFalse(updates.preference().exists())

    def test_disable_during_request_and_concurrent_start(self):
        updates.setting(True)
        started, done = threading.Event(), threading.Event()
        workers = []
        thread = threading.Thread

        def capture(**kwargs):
            workers.append(thread(**kwargs))
            return workers[-1]

        def slow():
            started.set()
            done.wait(3)
            return '800.0.0'

        with patch.object(updates, 'latest', side_effect=slow) as lookup, redirect_stdout(StringIO()), \
                patch.object(threading, 'Thread', side_effect=capture):
            notices = updates.Notices()
            try:
                self.assertTrue(started.wait(2))
                self.assertIsNone(updates.daily())
                self.assertTrue(notices.handle('/update off'))
            finally:
                done.set()
                workers[0].join(3)
            lookup.assert_called_once()
        self.assertFalse(notices.message)
        self.assertFalse(updates.preference().exists())

    def test_linked_preference_and_untrusted_metadata_fail_closed(self):
        path = updates.preference()
        path.parent.mkdir(parents=True)
        other = self.home / 'other'
        other.write_text('daily 0 -')
        other.chmod(0o600)
        path.symlink_to(other)
        with patch.object(updates, 'latest') as lookup, redirect_stdout(StringIO()) as output:
            updates.Notices().check()
            self.assertEqual(updates.command_line(['update', 'on']), 1)
            lookup.assert_not_called()
            lookup.side_effect = OSError('private error')
            self.assertEqual(updates.command_line(['update']), 1)
        self.assertNotIn('private error', output.getvalue())
        self.assertEqual(other.read_text(), 'daily 0 -')


class OwnerTests(Home):
    def setUp(self):
        super().setUp()
        self.state = self.home / '.local/state/ga1a'
        self.state.mkdir(mode=0o700, parents=True)
        self.root = self.home / '.local/share/ga1a-os'
        self.old = self.home / 'old.pyz'
        self.new = self.home / 'new.pyz'
        self.first = package.build(self.old, '1.9.0')
        self.second = package.build(self.new, '1.10.0')
        package.manage(self.old, 'install', self.root)

    def run_cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, '-EsB', '-m', 'ga1a_os.terminal', *args],
                                cwd=self.root / 'current', capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0 if ok else 1, result.stderr)
        return result.stdout + result.stderr

    def test_installed_upgrade_rollback_and_no_chat(self):
        self.assertIn('on', self.run_cli('update', 'on'))
        marker = self.home / '.config/ga1a/keep-loaded'
        marker.touch()
        args = ('--archive', self.new, '--sha256', self.second)
        self.assertIn('1.10.0 selected', self.run_cli('update', *args))
        package.manage(self.new, 'verify', self.root)
        self.run_cli('update', *args, ok=False)
        self.assertIn('1.9.0 selected', self.run_cli('rollback', '--archive', self.old, '--sha256', self.first))
        package.manage(self.old, 'verify', self.root)
        self.assertTrue(marker.exists())
        self.assertTrue(updates.preference().exists())

    def test_reject_damage_engine_change_busy_and_stale_session(self):
        args = ('update', '--archive', self.new, '--sha256')
        self.assertIn('mismatch', self.run_cli(*args, self.first, ok=False))
        with (self.state / 'lock').open('w') as lock:
            os.fchmod(lock.fileno(), 0o600)
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertIn('busy', self.run_cli(*args, self.second, ok=False))
        access = self.state / 'access.json'
        access.write_text('private session')
        self.assertIn('session', self.run_cli(*args, self.second, ok=False))
        self.assertEqual(access.read_text(), 'private session')
        access.unlink()
        files = package.contents()
        files['ga1a_os/runtime.sha256'] = b'other'
        other = self.home / 'other.pyz'
        with patch.object(package, 'contents', return_value=files):
            digest = package.build(other, '1.11.0')
        self.assertIn('Engine change', self.run_cli('update', '--archive', other, '--sha256', digest, ok=False))
        package.manage(self.old, 'verify', self.root)
        self.assertEqual(len(list((self.root / 'releases').iterdir())), 1)
