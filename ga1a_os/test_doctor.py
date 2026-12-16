"""Readiness checks with synthetic homes, no SSH or running model needed."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from ga1a_os import doctor, folder_trust
from ga1a_os.workspace import Workspace


HEALTHY = dict(version='1.13.0', python='3.10.12', gateway=True,
               context=32768, sleeping=False, MemAvailable=2101, MemTotal=15400,
               cpu=41250, gpu=39000, tj=42375)


class Doctor(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        env = patch.dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.out = StringIO()
        output = redirect_stdout(self.out)
        output.__enter__()
        self.addCleanup(output.__exit__,None,None,None)

    def test_workstation(self):
        reply = subprocess.CompletedProcess([],0,json.dumps(HEALTHY).encode())
        with patch.object(subprocess, 'run', return_value=reply) as call:
            self.assertEqual(doctor.run('This session only'),0)
        args, = call.call_args.args
        self.assertIn('BatchMode=yes',args)
        self.assertIn('StrictHostKeyChecking=yes',args)
        self.assertEqual(args[-2:],['jetson','exec python3 -IB -'])
        opts = call.call_args.kwargs
        self.assertEqual(opts['cwd'],self.home)
        self.assertLessEqual(opts['timeout'],15)
        self.assertNotIn(str(self.home).encode(),opts['input'])
        self.assertEqual(opts['stderr'],subprocess.DEVNULL)
        text = self.out.getvalue()
        for value in [doctor.CLIENT_VERSION,'1.13.0','SSH connected','This session only',
                      '3.10.12','32,768 context','2,101 of 15,400 MiB','GPU 39.0 °C']:
            self.assertIn(value,text)

    def test_folder_status_never_prompts_or_lists(self):
        root = self.home/'site'
        root.mkdir()
        with patch.object(Path,'cwd',return_value=self.home):
            self.assertIn('protected',doctor._project())
        with patch.object(Path,'cwd',return_value=root), patch.object(
                Workspace,'files',side_effect=AssertionError), patch('builtins.input',side_effect=AssertionError):
            self.assertEqual(doctor._project(),'Ask on launch')
            self.assertFalse((self.home/'.local').exists())
            folder_trust.Grant(Workspace(root)).remember()
            self.assertEqual(doctor._project(),'Trusted')

    def test_failed_connection(self):
        for error in [FileNotFoundError('sensitive'),subprocess.TimeoutExpired('sensitive',15),
                      subprocess.CalledProcessError(255,'sensitive'),subprocess.CalledProcessError(127,'sensitive')]:
            with patch.object(subprocess,'run',side_effect=error):
                self.assertEqual(doctor.run('Chat only'),1)
        text = self.out.getvalue()
        self.assertIn('ssh jetson',text)
        self.assertIn('OpenSSH',text)
        self.assertIn('Timed out',text)
        self.assertNotIn('sensitive',text)

    def test_unavailable_and_untrusted_output(self):
        for report in [dict(HEALTHY,gateway=False),dict(HEALTHY,context='secret'),
                       dict(HEALTHY,version='1.13.0\x1b[2Jsecret',python='secret'), [],
                       dict(HEALTHY,gateway='secret',gpu='secret')]:
            reply = subprocess.CompletedProcess([],0,json.dumps(report).encode())
            with patch.object(subprocess,'run',return_value=reply):
                self.assertEqual(doctor.run('Chat only'),1)
        self.assertNotIn('secret',self.out.getvalue())
        self.assertNotIn('\x1b',self.out.getvalue())

    def test_local_probe_installed_and_missing(self):
        # Exercise the exact stdin program against only this temporary release.
        with patch.object(doctor,'_ssh',side_effect=AssertionError):
            self.assertEqual(doctor.run(local=True),1)
            self.assertFalse((self.home/'.local').exists())
            root = self.home/'.local/share/ga1a-os/current/ga1a_os'
            root.mkdir(parents=True)
            (root/'__init__.py').touch()
            (root/'updates.py').write_text('def current(): return "1.13.0"')
            (root/'headless.py').write_text("""
from pathlib import Path
STATE = Path.home()/'session'
def session(state):
    return "private data"
def get(port,path,timeout):
    assert port == 8094 and timeout <= 3
    return {'health':{'status':'ok'},'props':{'default_generation_settings':{'n_ctx':32768},
                                               'is_sleeping':True}}[path]
""")
            (root/'terminal.py').write_text("""
def request(info,path):
    assert path == '/models' and info == "private data"
    yield b'{"data":[{"id":"qwen4-off"}]}'
""")
            self.assertEqual(doctor.run(local=True),1)
            (self.home/'session').mkdir()
            (self.home/'session/access.json').touch()
            self.assertEqual(doctor.run(local=True),0)
        text = self.out.getvalue()
        self.assertIn('Sleeping',text)
        self.assertIn('1.13.0',text)
        self.assertNotIn('private data',text)
        self.assertNotIn('SSH connected',text)
        self.assertFalse((root/'__pycache__').exists())
