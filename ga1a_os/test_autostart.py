"""Run the reference boot command only against a disposable fake launcher."""
import configparser
import fcntl
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest


def unit(name):
    config = configparser.ConfigParser(interpolation=None)
    with Path(__file__).with_name(name).open() as source:
        config.read_file(source)
    return config


class StartupTests(unittest.TestCase):
    def test_attached_gateway(self):
        gateway = unit('ga1a-reference.service')
        for field in ('Requires', 'After'):
            self.assertIn('ga1a-reference-start.service', gateway['Unit'][field].split())
        self.assertEqual(gateway['Install']['WantedBy'], 'default.target')
        command = shlex.split(gateway['Service']['ExecStart'])
        self.assertEqual(command[-4:], ['ga1a_os.headless', 'serve', '--runtime', '%h/qwen4'])
        self.assertNotIn('--own-engine', command)
        self.assertEqual(gateway['Service']['Restart'], 'no')

    @unittest.skipUnless(Path('/usr/bin/flock').is_file(), 'requires Linux flock')
    def test_lock_profile_and_launch(self):
        settings = unit('ga1a-reference-start.service')['Service']
        self.assertEqual(settings['WorkingDirectory'], '%h/qwen4')
        command = shlex.split(settings['ExecStart'])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'runs').mkdir()
            launcher = root/'qwen4'
            launcher.write_text('#!/bin/sh\nprintf "%s\\n" "$@" >>calls\nexit 0\n')
            launcher.chmod(0o700)
            calls = root/'calls'

            def attempt():
                return subprocess.run(command, cwd=root, timeout=5).returncode

            (root/'profile.boost72').write_text('reference')
            (root/'profile').write_text('other')
            self.assertNotEqual(attempt(), 0)
            self.assertEqual((root/'profile').read_text(), 'other')
            (root/'profile').write_text('reference')
            with (root/'runs/lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                self.assertNotEqual(attempt(), 0)
            self.assertFalse(calls.exists())
            self.assertEqual(attempt(), 0)
            self.assertEqual(calls.read_text(), 'start\n')
            launcher.write_text('#!/bin/sh\nexit 7\n')
            self.assertEqual(attempt(), 7)
