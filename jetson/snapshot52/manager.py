"""Manage a single isolated run. The monitor owns both the trial server and client."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import traceback
import urllib.request

import monitor


BUNDLE = Path(__file__).resolve().parent
SERVER = Path('llama.cpp/build/bin/llama-server')
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
cancelled = False


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def cancel(*_):
    global cancelled
    cancelled = True


def command(*args):
    return subprocess.check_output(args, timeout=20, text=True).strip()


def slots(port):
    with HTTP.open(f'http://127.0.0.1:{port}/slots', timeout=5) as response:
        slot, = json.load(response)
    require(slot['is_processing'] is False and slot['n_ctx'] == 32768, 'Busy or wrong slot')


def processes():
    p = subprocess.run(['pgrep', '-x', 'llama-server'], capture_output=True, text=True, timeout=5)
    require(p.returncode in (0, 1), 'Cannot check inference processes')
    return [int(row) for row in p.stdout.splitlines()]


def check_profile():
    require(Path('profile').read_bytes() == (BUNDLE/'profile.boost').read_bytes(), 'Expected boost profile')
    command('sha256sum', '--quiet', '-c', BUNDLE/'runtime.sha256')
    command('sha256sum', '--quiet', '-c', BUNDLE/'boost.sha256')


def loaded(pid):
    maps = Path(f'/proc/{pid}/maps').read_text().splitlines()
    paths = {line.rsplit(None, 1)[-1] for line in maps}
    libraries = []
    for row in (BUNDLE/'boost.sha256').read_text().splitlines():
        _, name = row.split('  ')
        if '.so' in name:
            require(str(Path(name).resolve()) in paths, 'Unexpected library mapping')
            libraries.append(name)
    require(len(libraries) == 4, 'Unexpected library count')
    return libraries


def quiet():
    require(not command('ss', '-ntH', 'state', 'established', 'sport = :8094'), 'Active 8094 client')
    require(not command('ss', '-lntH', 'sport = :18094'), 'Trial port in use')


def prior_state():
    quiet()
    pids = processes()
    if not pids:
        require(not command('ss', '-lntH', 'sport = :8094'), 'Chat port in use')
        return None
    pid = int(Path('logs/server.pid').read_text())
    require(pids == [pid] and Path(f'/proc/{pid}/exe').resolve() == SERVER.resolve(), 'Unexpected server')
    args = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
    require(args[args.index(b'--port')+1] == b'8094' and
            args[args.index(b'--host')+1] == b'127.0.0.1' and
            b'--slot-save-path' not in args, 'Wrong chat server')
    with HTTP.open('http://127.0.0.1:8094/props', timeout=5) as response:
        sleeping = json.load(response).get('is_sleeping', False)
    require(type(sleeping) is bool, 'Unknown sleep state')
    if not sleeping:
        slots(8094)
        loaded(pid)
    quiet()
    return pid


def preflight():
    check_profile()
    require(command('git', '-C', 'llama.cpp', 'rev-parse', 'HEAD') ==
            (BUNDLE/'upstream').read_text().strip(), 'Unexpected llama.cpp revision')
    require(not command('git', '-C', 'llama.cpp', 'status', '--porcelain'), 'Modified llama.cpp tree')
    require(shutil.disk_usage(BUNDLE).free >= 4 * 1024**3, 'Less than 4 GiB free')
    monitor.check(monitor.sample())
    (BUNDLE/'profile.before').write_bytes(Path('profile').read_bytes())


def stop_idle(pid):
    # Hold logs/launch.lock through the experiment. A pidfd cannot signal a reused PID.
    fd = os.pidfd_open(pid)
    try:
        require(prior_state() == pid and not cancelled, 'Service changed or cancellation requested')
        signal.pidfd_send_signal(fd, signal.SIGTERM)
    finally:
        os.close(fd)


def wait_stopped():
    for _ in range(60):
        if not processes():
            return
        time.sleep(1)
    raise RuntimeError('Chat shutdown incomplete')


def guarded(options):
    quiet()
    require(not processes(), 'Another model process active')
    argv = [sys.executable, '-B', 'tune/monitor.py', BUNDLE/'guard.csv',
            sys.executable, '-B', BUNDLE/'worker.py', *options]
    with subprocess.Popen(argv, close_fds=True) as guard:
        while guard.poll() is None:
            if cancelled:
                guard.terminate()
                guard.wait()
                raise RuntimeError('Trial cancelled')
            time.sleep(0.25)
        require(guard.returncode == 0, 'Guard or trial failed')


def restore():
    check_profile()
    # close_fds is the subprocess equivalent of 9>&-. No inherited experiment lock.
    subprocess.run(['./qwen4', 'start'], check=True, timeout=600, close_fds=True)
    with HTTP.open('http://127.0.0.1:8094/health', timeout=5) as response:
        require(json.load(response)['status'] == 'ok', 'Chat unhealthy')
    require(prior_state() is not None, 'Chat missing after restore')


def session(options):
    preflight()
    restart = False
    try:
        with open('logs/launch.lock', 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            pid = prior_state()
            require(not cancelled, 'Cancelled before start')
            (BUNDLE/'state.before').write_text('running' if pid else 'stopped')
            scratch = BUNDLE/'slots'
            scratch.mkdir(mode=0o700)
            identity = scratch.lstat()
            try:
                if pid:
                    stop_idle(pid)
                    restart = True
                    wait_stopped()
                require(not cancelled, 'Cancelled before test')
                guarded(options)
            finally:
                require(os.path.samestat(identity, scratch.lstat()), 'Scratch directory replaced')
                shutil.rmtree(scratch)
    finally:
        if restart:
            restore()
            print('Restored chat', flush=True)
    check_profile()
    require((prior_state() is not None) == bool(pid), 'Prior state mismatch')


def main():
    status = 1
    try:
        require(os.path.samestat(os.fstat(9), Path('runs/lock').stat()), 'Use the run wrapper')
        fcntl.flock(9, fcntl.LOCK_EX | fcntl.LOCK_NB)
        os.set_inheritable(9, False)
        signal.signal(signal.SIGINT, cancel)
        signal.signal(signal.SIGTERM, cancel)
        require(sys.argv[1:] in ([], ['--smoke']), 'Expected optional --smoke')
        session(sys.argv[1:])
        status = 130 if cancelled else 0
    except Exception:
        traceback.print_exc()
    finally:
        (BUNDLE/'exit').write_text(f'{status}\n')
    return status


if __name__ == '__main__':
    sys.exit(main())
