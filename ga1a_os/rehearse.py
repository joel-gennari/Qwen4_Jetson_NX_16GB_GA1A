"""Exercise a separate installed package and staged engine inside the one-second guard."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def exercise(release, root, state):
    if state.exists() or state.is_symlink():
        raise ValueError('Use a fresh session directory')
    python = [sys.executable, '-EsB', '-m']
    start = time.monotonic()
    child = subprocess.Popen([*python, 'ga1a_os.headless','serve','--own-engine','--trial',
                              '--runtime',str(root),'--state',str(state)],
                             cwd=release, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    try:
        while not (state/'access.json').is_file():
            if child.poll() is not None or time.monotonic()-start > 360:
                raise RuntimeError('Private engine failed to start')
            time.sleep(.5)
        ready = round(time.monotonic()-start,3)
        detail = json.loads(subprocess.check_output(
            [*python, 'ga1a_os.headless','status','--runtime',str(root),'--state',str(state)],cwd=release))
        if detail['sleeping'] is not False or detail['context'] != 32768:
            raise ValueError('Unexpected slot')
        result = json.loads(subprocess.check_output(
            [*python,'ga1a_os.smoke','--state',str(state),'--infer'],cwd=release,timeout=120))
    finally:
        if child.poll() is None:
            child.terminate()
            child.wait(55)
    if child.returncode or (state/'access.json').exists():
        raise RuntimeError('Check engine shutdown')
    return dict(ready_with_hashes_s=ready, model=detail, gateway=result, session_closed=True)


if __name__ == '__main__':
    def stop(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,stop)
    os.umask(0o077)
    print(json.dumps(exercise(*(Path(arg).resolve() for arg in sys.argv[1:]))))
