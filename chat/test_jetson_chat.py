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
from unittest.mock import patch
import urllib.request

import jetson_chat


class TestJetsonChat(unittest.TestCase):
    def test_launch_after_update(self):
        # Run the actual install command against a disposable local home instead of SSH.
        with tempfile.TemporaryDirectory(dir='/tmp') as folder:
            home=Path(folder)
            source=home/'source'
            for name in jetson_chat.FILES:
                file=source/name
                file.parent.mkdir(parents=True,exist_ok=True)
                file.write_bytes((jetson_chat.ROOT/name).read_bytes())
            network=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            def script(port):
                with network.open(f'http://127.0.0.1:{port}/folders.js',timeout=3) as response:
                    return response.read()
            with patch.dict(os.environ,HOME=folder), patch.object(jetson_chat,'ROOT',source), \
                    patch.object(jetson_chat,'SSH',['sh','-c','exec sh -c "$1"']):
                running=[]
                try:
                    first,original=jetson_chat.remote('connect')
                    running.append(original)
                    port,key,active=json.loads(first)
                    self.assertEqual(active,original)
                    self.assertTrue(jetson_chat.matches(port,key))
                    old=script(port)
                    (source/'chat/folders.js').write_bytes(old+b'\n// new version\n')
                    second,current=jetson_chat.remote('connect')
                    running.append(current)
                    new_port,new_key,active=json.loads(second)
                    self.assertEqual(active,current)
                    self.assertNotEqual(original,current)
                    self.assertTrue(jetson_chat.matches(new_port,new_key))
                    self.assertEqual(script(new_port),(source/'chat/folders.js').read_bytes())
                    self.assertEqual(script(port),old)
                    self.assertTrue(jetson_chat.remote('connect')[0]==second)
                    self.assertTrue(jetson_chat.remote('connect',original)[0]==first)
                    self.assertCountEqual(jetson_chat.remote('sessions')[0].splitlines(),
                                          [original,current+' (current)'])
                    self.assertEqual(jetson_chat.remote('stop',original)[0],'stopped')
                    running.remove(original)
                    self.assertTrue(jetson_chat.matches(new_port,new_key))
                finally:
                    for version in running:
                        jetson_chat.remote('stop',version)

    def test_mismatch_never_opens_stale_page(self):
        with patch.object(jetson_chat,'remote',return_value=(json.dumps([1,'dummy','old']),'new')), \
                patch.object(jetson_chat,'matches') as probe:
            with self.assertRaisesRegex(SystemExit,'version mismatch'):
                jetson_chat.launch()
            probe.assert_not_called()

    def test_legacy_session_requires_explicit_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            old=Path(folder)/'control.sock'
            old.touch()
            with patch.object(jetson_chat,'HOME',Path(folder)), \
                    patch.object(Path,'is_socket',return_value=True), \
                    patch.object(jetson_chat,'control',return_value='private response') as request:
                self.assertEqual(list(jetson_chat.sessions()),['legacy'])
                self.assertEqual(jetson_chat.attach('connect','legacy'),'private response')
                request.assert_called_with('connect',old)
                self.assertEqual(jetson_chat.attach('stop','legacy'),'private response')
                request.assert_called_with('stop',old)
                request.side_effect=FileNotFoundError
                with self.assertRaisesRegex(SystemExit,'no longer running'):
                    jetson_chat.attach('connect','legacy')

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
                    path.parent.mkdir(exist_ok=True,parents=True)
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
