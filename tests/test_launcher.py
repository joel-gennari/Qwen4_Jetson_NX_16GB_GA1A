"""Run only the child redirections from the launcher against a harmless shell."""
from pathlib import Path
import subprocess
import unittest


class Launcher(unittest.TestCase):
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
