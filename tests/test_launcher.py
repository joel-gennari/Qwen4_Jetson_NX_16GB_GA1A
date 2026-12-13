"""Test launcher behavior with disposable files and no Jetson connection."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class Launcher(unittest.TestCase):
    def test_mac_launch_uses_current_checkout(self):
        with tempfile.TemporaryDirectory(prefix='Chat launcher ') as folder:
            root=Path(folder)
            launcher=root/'Qwen4.command'
            launcher.write_bytes((Path(__file__).resolve().parents[1]/launcher.name).read_bytes())
            (root/'chat').mkdir()
            helper=root/'chat/server.py'
            for name,body in [('ssh','exit 0'),('curl','exit 0'),('open','echo "browser $1"')]:
                stub=root/name
                stub.write_text('#!/bin/sh\n'+body+'\n')
                stub.chmod(0o700)
            env=dict(os.environ,HOME=folder,PATH=folder+os.pathsep+os.environ['PATH'])
            env.pop('QWEN4_EXPERIMENTAL_LAB',None)
            def launch(*args):
                return subprocess.check_output(['bash',str(launcher),*args],cwd=root.parent,
                                               env=env,text=True,timeout=5).strip()
            helper.write_text('print("first")')
            self.assertEqual(launch(),'first')
            helper.write_text('import os\nprint("updated",os.environ.get("QWEN4_EXPERIMENTAL_LAB","normal"))')
            self.assertEqual(launch(),'updated normal')
            self.assertEqual(launch('--boost'),'updated normal')
            self.assertEqual(launch('--lab'),'updated 1')
            self.assertEqual(launch('--raw'),'browser http://127.0.0.1:8094/')
            self.assertEqual(launch('--no-browser'),'Qwen4 is available at http://127.0.0.1:8094/')

    def test_server_drops_both_locks(self):
        launcher = (Path(__file__).resolve().parents[1]/'jetson/qwen4').read_text()
        line, = [s for s in launcher.splitlines() if '>"$log" 2>&1 </dev/null' in s]
        redirects = line.split('</dev/null', 1)[1].strip()
        self.assertTrue(redirects.endswith('&'))
        # Write explicitly to each descriptor. Success would keep the lock alive.
        result = subprocess.run(['bash', '-c', 'exec 8>/dev/null 9>/dev/null\n'
                                 "bash -c 'echo x >&8 && exit 8; echo x >&9 && exit 9; exit 0' "
                                 + redirects + '\nwait "$!"'], capture_output=True)
        self.assertEqual(result.returncode, 0)
