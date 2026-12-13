"""Exercise the packaged helper on loopback with a temporary home and no model."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

import jetson_chat


class TestJetsonChat(unittest.TestCase):
    def test_private_rejoin(self):
        with tempfile.TemporaryDirectory() as folder:
            home=Path(folder)
            base=home/'.cache/qwen4-browser'
            build=base/'fixture'
            build.mkdir(parents=True)
            with tarfile.open(fileobj=io.BytesIO(jetson_chat.bundle())) as archive:
                self.assertEqual(archive.getnames(),jetson_chat.FILES)
                for entry in archive:
                    self.assertTrue(entry.isfile() and '..' not in entry.name and not entry.name.startswith('/'))
                    path=build/entry.name
                    path.parent.mkdir(exist_ok=True)
                    path.write_bytes(archive.extractfile(entry).read())
            def command(op):
                return subprocess.check_output([sys.executable,'-B',str(build/'chat/jetson_chat.py'),op],
                    cwd=build,env=dict(os.environ,HOME=str(home)),timeout=10).decode().strip()
            try:
                port,key,version=json.loads(command('connect'))
                self.assertEqual(version,'fixture')
                self.assertTrue(jetson_chat.matches(port,key))
                self.assertFalse(jetson_chat.matches(port,'unrelated'))
                self.assertTrue(json.loads(command('connect'))==[port,key,version])
            finally:
                self.assertEqual(command('stop'),'stopped')
