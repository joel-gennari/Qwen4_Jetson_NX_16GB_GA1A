"""Host-owned, opt-in offline oracle. Never run project commands or test labels."""
import json
import os
from pathlib import Path
import signal
import subprocess

from .task import STEPS

CHECK = Path(__file__).with_name('browser.cjs').resolve()


def verify(key, files):
    targets = {k: path for k, path, *_ in STEPS}
    needs = next(n for k, _, n, *_ in STEPS if k == key)
    if set(files) != {targets[k] for k in [key, *needs]}:
        raise ValueError('Unexpected source scope')
    if any(len(v.encode()) > 65536 for v in files.values()):
        return [dict(rule='size', detail='Keep each module below 64 KiB.')]
    with subprocess.Popen(['node', CHECK], cwd=CHECK.parent, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                          start_new_session=True, env={k:os.environ[k] for k in
                          ('PATH','HOME','TMPDIR','NODE_PATH') if k in os.environ}) as proc:
        try:
            out,_=proc.communicate(json.dumps(dict(key=key,files=files)),timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid,signal.SIGKILL)
            raise RuntimeError('Browser probe timed out') from None
        if proc.returncode or len(out)>4096:
            raise RuntimeError('Browser probe unavailable')
    return json.loads(out)
