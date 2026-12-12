"""Hold a guarded Jetson session for the lifetime of the chat helper."""
from contextlib import contextmanager
from pathlib import Path
import select
import subprocess
import sys

URL='http://127.0.0.1:18094/'
COMMAND=['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=8','-o','ControlPath=none',
         '-o','ServerAliveInterval=15','-o','ExitOnForwardFailure=yes',
         '-L','127.0.0.1:18094:127.0.0.1:18094','jetson','exec bash ~/qwen4/resident24/session']


@contextmanager
def session():
    print('Starting the 32K session. Ordinary chat pauses until you close this helper.',flush=True)
    command=COMMAND if sys.platform=='darwin' else ['bash',str(Path.home()/'qwen4/resident24/session')]
    with subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,start_new_session=True) as proc:
        try:
            if not select.select([proc.stdout],[],[],210)[0] or proc.stdout.readline()!=b'resident24\n':
                raise RuntimeError('Session unavailable. Check for idle boost and an installed resident runtime.')
            yield proc
        finally:
            print('Closing the session and checking restoration…',flush=True)
            proc.stdin.close()
            rc=proc.wait()
            if rc:
                print('Session exited with an error. Check Jetson status before retrying.',file=sys.stderr)
            else:
                print('Boost restored.',flush=True)
