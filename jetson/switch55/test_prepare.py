from pathlib import Path
import hashlib
import subprocess
import tempfile
import unittest

from jetson.switch55.prepare import prepare


class Staging(unittest.TestCase):
    def test_stage_pinned_guard(self):
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as work:
            out = Path(work)/'bundle'
            prepare(out)
            sums = {name:digest for digest,name in
                    (row.split('  ') for row in (out/'inputs.sha256').read_text().splitlines())}
            self.assertEqual(set(sums), {p.name for p in out.iterdir()}-{'inputs.sha256'})
            for name in sums:
                self.assertEqual(sums[name], hashlib.sha256((out/name).read_bytes()).hexdigest())
            for name in ('run','manager.py'):
                self.assertEqual((out/name).read_bytes(),(root/'jetson/snapshot52'/name).read_bytes())
            self.assertEqual((out/'worker52.py').read_bytes(),(root/'jetson/snapshot52/worker.py').read_bytes())
            self.assertEqual((out/'worker.py').read_bytes(),(root/'jetson/switch55/worker.py').read_bytes())
            self.assertIn("'--ctx-checkpoints', '1'",(out/'worker.py').read_text())
            self.assertEqual((out/'slot52.py').read_bytes(),(root/'quality/snapshot52/client.py').read_bytes())
            self.assertEqual((out/'history55.py').read_bytes(),(root/'chat/history55.py').read_bytes())
            subprocess.run(['python3','-B',out/'client.py','--help'],check=True,
                           cwd=work,capture_output=True)
            with self.assertRaises(FileExistsError):
                prepare(out)
        with self.assertRaises(ValueError):
            prepare(root/'forbidden')
