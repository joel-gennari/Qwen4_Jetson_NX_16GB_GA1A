"""Simulate setup decisions without touching SSH, services or the real home."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import setup_ga1a as setup


class Setup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.launcher = self.home/'.local/bin/ga1a'
        self.out = StringIO()
        scope = redirect_stdout(self.out)
        scope.__enter__()
        self.addCleanup(scope.__exit__,None,None,None)
        for obj, attr in ((setup.doctor,'run'), (subprocess,'run')):
            mock = patch.object(obj,attr)
            setattr(self,'probe' if obj is setup.doctor else 'run_command',mock.start())
            self.addCleanup(mock.stop)
        self.probe.return_value = 0
        self.run_command.return_value.returncode = 0

    def test_check_new_install_existing_and_advisory(self):
        self.assertEqual(setup.workstation(self.home, True), 1)
        self.assertFalse(self.launcher.parent.exists())
        self.assertEqual(setup.workstation(self.home, False), 0)
        self.assertEqual(self.launcher.read_bytes(), setup.install_desktop.archive())
        self.assertEqual(self.run_command.call_args.args[0][-2:], [str(self.launcher),'doctor'])
        stamp = self.launcher.stat().st_ino
        self.assertEqual(setup.workstation(self.home, True), 0)
        self.run_command.return_value.returncode = 1
        self.assertEqual(setup.workstation(self.home, False), 1)
        self.assertEqual(self.launcher.stat().st_ino,stamp)
        self.assertIn('ga1a doctor',self.out.getvalue())

    def test_upgrade_requires_choice_preserves_original(self):
        setup.workstation(self.home, False)
        data = self.launcher.read_bytes()+b'old'
        self.launcher.write_bytes(data)
        with patch('builtins.input', return_value=''):
            self.assertEqual(setup.workstation(self.home,False),1)
        self.assertEqual(self.launcher.read_bytes(),data)
        with patch('builtins.input', return_value='y'):
            self.assertEqual(setup.workstation(self.home,False),0)
        backup, = self.launcher.parent.glob('ga1a-backup-*')
        self.assertEqual(backup.read_bytes(),data)
        self.assertEqual(self.launcher.read_bytes(),setup.install_desktop.archive())

    def test_no_replacement_of_unrelated_command(self):
        self.launcher.parent.mkdir(parents=True)
        self.launcher.write_bytes(b'owner command')
        with self.assertRaises(ValueError):
            setup.workstation(self.home,False)
        self.assertEqual(self.launcher.read_bytes(),b'owner command')
        self.run_command.assert_not_called()

    def test_unprovisioned_and_existing_jetson(self):
        with self.assertRaisesRegex(ValueError,'boost72'):
            setup.jetson(self.home,False)
        (self.home/'.local/share/ga1a-os').mkdir(parents=True)
        self.assertEqual(setup.jetson(self.home,False),0)
        self.probe.assert_called_once_with(local=True)
        self.run_command.assert_not_called()

    def test_fresh_target_check_refusal_failure_and_start(self):
        (self.home/'qwen4/runs').mkdir(parents=True)
        self.assertEqual(setup.jetson(self.home,True),0)
        self.assertEqual(self.run_command.call_args.args[0][-1],'--check')
        self.run_command.reset_mock()
        with patch('builtins.input',return_value=''):
            self.assertEqual(setup.jetson(self.home,False),1)
        self.run_command.assert_not_called()
        self.run_command.return_value.returncode = 2
        with patch('builtins.input',return_value='y'):
            self.assertEqual(setup.jetson(self.home,False),2)
        self.assertEqual(self.run_command.call_count,1)
        self.run_command.return_value.returncode = 0
        self.run_command.reset_mock()
        with patch('builtins.input',side_effect=['y','n']):
            self.assertEqual(setup.jetson(self.home,False),0)
        self.assertEqual(self.run_command.call_count,1)
        self.probe.assert_not_called()
        self.run_command.reset_mock()
        with patch('builtins.input',return_value='y'), patch.object(setup.time,'sleep'):
            self.assertEqual(setup.jetson(self.home,False),0)
        self.assertEqual([call.args[0][-1] for call in self.run_command.call_args_list],
                         ['--keep-loaded','daemon-reload','ga1a-reference.service'])
        self.probe.assert_called_once_with(local=True)
