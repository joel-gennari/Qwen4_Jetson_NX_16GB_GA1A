"""One explicit stdin prompt on a temporary ISTA 64K slot. No project tools."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile


def ask(r, prompt):
    if not prompt.strip():
        raise ValueError('Empty prompt')
    s = r.s
    with r.lock(r.h.STATE/r.SWITCH):
        r.stop_idle()
        try:
            with r.lock(s.ROOT/'runs/lock'), tempfile.TemporaryDirectory(dir=s.ROOT/'runs') as folder:
                work = Path(folder)
                r.environment_clear()
                _, options, _, libs = r.settings(work)
                with s.running_ista(work, r.terminal, 65536, (*options, '-ctk', 'q8_0', '-ctv', 'q8_0'),
                                    batch=256, libraries=libs) as model:
                    request = dict(model='qwen4', messages=[dict(role='user',content=prompt)],
                                   chat_template_kwargs=dict(enable_thinking=True), qwen4_mode='coding')
                    with model.http('/v1/chat/completions/input_tokens', request) as response:
                        count = json.load(response)['input_tokens']
                    if type(count) is not int or not 0 < count <= 64512:
                        raise s.SwitchError('ISTA 64K requires 1 to 64,512 rendered input tokens.')
                    print(f'ISTA 64K · {count:,} input tokens · 1,024 reserved', file=sys.stderr, flush=True)
                    history = []
                    model.answer(history, prompt, 'short', quiet=True)
                    return history[-1]['content']
        finally:
            r.start()


def remote():
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    sys.path.insert(0, str(Path.home()/'.local/share/ga1a-os/current'))
    import ga1a_os
    ga1a_os.__path__.insert(0, str(Path.home()/'.local/share/ga1a-ista/current/ga1a_os'))
    from ga1a_os import ista_resident as r
    prompt = sys.stdin.read()
    try:
        with redirect_stdout(StringIO()):
            reply = ask(r, prompt)
    except r.s.SwitchError as exc:
        raise SystemExit(str(exc)) from None
    except Exception:
        raise SystemExit('Trial or restoration failed. Check ga1a doctor.') from None
    print(reply)


def main():
    if sys.argv[1:] or sys.stdin.isatty():
        raise SystemExit('Pipe one prompt into python3 -B -m jetson.ista143.ask. This pauses an idle gateway and renews its key.')
    prompt = sys.stdin.read()
    if not prompt.strip():
        raise SystemExit('No input. Left the Jetson alone.')
    # Only trusted source enters the SSH command. The prompt travels on stdin.
    script = Path(__file__).read_text()
    print('Temporary ISTA 64K. Pausing the idle gateway and restoring 32K with a new key on exit.', file=sys.stderr)
    command = 'python3 -IB -c ' + shlex.quote(script) + ' --remote'
    result = subprocess.run(['/usr/bin/ssh', '-T', '-o', 'StrictHostKeyChecking=yes',
                             '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
                             '-o', 'ServerAliveInterval=10', '-o', 'ServerAliveCountMax=6',
                             'jetson', command], text=True, input=prompt)
    if result.returncode:
        raise SystemExit('No confirmed result. Check ga1a doctor.')


if __name__ == '__main__':
    if sys.argv == ['-c', '--remote']:
        remote()
    else:
        main()
