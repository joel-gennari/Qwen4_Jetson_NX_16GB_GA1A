"""Hold a guarded Jetson session for the lifetime of the chat helper."""
from contextlib import contextmanager
import os
from pathlib import Path
import select
import subprocess
import sys

URL='http://127.0.0.1:18094/'
SSH=['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=8','-o','ControlPath=none',
         '-o','ServerAliveInterval=15','-o','ExitOnForwardFailure=yes',
         '-L','127.0.0.1:18094:127.0.0.1:18094','jetson']
AUTO='if test -f ~/qwen4/resident29/manifest; then exec bash ~/qwen4/resident29/session; else exec bash ~/qwen4/resident24/session; fi'


def command():
    version=os.environ.get('QWEN4_RESIDENT_VERSION','auto')
    if version not in ('auto','24','29'):
        raise ValueError('Choose auto, 24 or 29 for QWEN4_RESIDENT_VERSION.')
    if sys.platform=='darwin':
        return SSH+[AUTO if version=='auto' else f'exec bash ~/qwen4/resident{version}/session']
    root=Path.home()/'qwen4'
    if version=='auto':
        version='29' if (root/'resident29/manifest').is_file() else '24'
    return ['bash',str(root/f'resident{version}/session')]


class Session:
    def __init__(self, process, banner):
        self.process=process
        self.adaptive=banner==b'resident29\n'

    def poll(self):
        return self.process.poll()

    @property
    def returncode(self):
        return self.process.returncode


@contextmanager
def session():
    print('Starting the 32K session. Ordinary chat pauses until you close this helper.',flush=True)
    with subprocess.Popen(command(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,start_new_session=True) as proc:
        try:
            banner=proc.stdout.readline() if select.select([proc.stdout],[],[],210)[0] else b''
            if banner not in (b'resident24\n',b'resident29\n'):
                raise RuntimeError('Session unavailable. Check for idle boost and an installed resident runtime.')
            yield Session(proc,banner)
        finally:
            print('Closing the session and checking restoration…',flush=True)
            proc.stdin.close()
            rc=proc.wait()
            if rc:
                print('Session exited with an error. Check Jetson status before retrying.',file=sys.stderr)
            else:
                print('Boost restored.',flush=True)
