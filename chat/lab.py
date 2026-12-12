"""One opt-in, guarded turn on the local Jetson or the fixed SSH alias."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys

MODES = ('direct','loop','k16','k16_alpha')
ROOT = Path.home()/'qwen4'


def command(mode):
    if mode not in ('check',*MODES):
        raise ValueError('Unknown experiment.')
    if sys.platform=='darwin':
        return ['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=5',
                '-o','ClearAllForwardings=yes','-o','ServerAliveInterval=15','jetson',
                'cd ~/qwen4 && exec bash lab23/turn '+mode]
    return ['bash',str(ROOT/'lab23/turn'),mode]


def available():
    if os.getenv('QWEN4_EXPERIMENTAL_LAB')!='1':
        return False
    try:
        check = subprocess.run(command('check'),stdin=subprocess.DEVNULL,capture_output=True,timeout=10)
        return check.returncode==0 and check.stdout.strip()==b'lab23'
    except (OSError,subprocess.TimeoutExpired):
        return False


@contextmanager
def completion(mode,payload):
    if mode not in MODES:
        raise ValueError('Unknown experiment.')
    # Keep user content out of arguments, the shell, logs and files.
    body = json.dumps(dict(payload,cache_prompt=False),ensure_ascii=False).encode()+b'\n'
    if len(body)>131072:
        raise ValueError('Experimental request too large. Start a fresh chat.')
    with subprocess.Popen(command(mode),stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        try:
            try:
                with proc.stdin:
                    proc.stdin.write(body)
            except BrokenPipeError as exc:
                raise RuntimeError('The trial stopped before accepting your question. Check the Jetson.') from exc
            yield proc.stdout
        finally:
            # Restoration runs on the board even if the browser disconnects.
            for _ in proc.stdout:
                pass
            rc = proc.wait()
        if rc:
            raise RuntimeError('Experimental request failed. Check idle boost, the trial installation and Jetson health.')
