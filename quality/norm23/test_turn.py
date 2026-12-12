"""Exercise the shell and stdin contract without invoking SSH or a real server."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


@unittest.skipUnless(shutil.which('sha256sum') and shutil.which('bash'), 'Requires bash and sha256sum')
class Turn(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.root=self.home/'qwen4'
        for name in ('runs','tune','round12','lab23'):
            (self.root/name).mkdir(parents=True)
        for name in ('profile','profile.boost'):
            (self.root/name).write_text('boost')
        self.script=self.root/'lab23/turn'
        shutil.copyfile(Path(__file__).with_name('turn'),self.script)
        checksum=hashlib.sha256(self.script.read_bytes()).hexdigest()
        (self.root/'lab23/manifest').write_text(checksum+'  lab23/turn\n')
        (self.root/'round12/isolate').write_text("""
out=$1
mkdir "$out"
exec 9>runs/lock
trap 'echo "${LD_LIBRARY_PATH:-clean} $?" >"$out/restored"' EXIT
""")
        (self.root/'tune/monitor.py').write_text("""
import os,sys
assert sys.stdin.readline().strip()=='synthetic question'
print(os.environ['PROBE_START'],os.environ['QWEN4_TOPK'])
sys.exit(int(os.environ['FAKE_RC']))
""")

    def invoke(self,mode,rc=0):
        env=dict(HOME=str(self.home),PATH=os.environ['PATH'],FAKE_RC=str(rc))
        return subprocess.run(['bash',str(self.script),mode],env=env,text=True,capture_output=True,
                              input='synthetic question\n',timeout=10)

    def test_one_turn_and_failure(self):
        for mode,key in [('direct','0 8'),('loop','16 8'),('k16','0 16'),('k16_alpha','0 16a')]:
            run=self.invoke(mode)
            self.assertEqual((run.returncode,run.stdout.strip()),(0,key))
        self.assertEqual(self.invoke('loop',7).returncode,7)
        restored=[p.read_text().strip() for p in self.root.glob('runs/*/run/restored')]
        self.assertCountEqual(restored,['clean 0']*4+['clean 7'])
        for path in self.root.glob('runs/*/status'):
            self.assertNotIn('synthetic question',path.read_text())

    def test_rejects_before_isolation(self):
        self.assertEqual(self.invoke('check').stdout,'lab23\n')
        self.assertNotEqual(self.invoke('bad').returncode,0)
        (self.root/'profile').write_text('wide')
        self.assertNotEqual(self.invoke('loop').returncode,0)
        self.assertEqual(list((self.root/'runs').iterdir()),[])
