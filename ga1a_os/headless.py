"""One local browser session and authenticated editor API on a verified Jetson."""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import platform
import secrets
import signal
import stat
import subprocess
import sys
from tempfile import NamedTemporaryFile
import threading
import time
import urllib.request

from ga1a_os import engine

STATE = Path.home()/'.local/state/ga1a'
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def private(path):
    if any((p/'.git').exists() for p in (path.resolve(), *path.resolve().parents)):
        raise ValueError('Keep session credentials outside Git')
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if info.st_uid != os.getuid() or info.st_mode != stat.S_IFDIR | 0o700:
        raise ValueError('Use a private directory owned by this user')


def check_board():
    if os.geteuid() == 0 or platform.machine() != 'aarch64' or sys.platform != 'linux':
        raise ValueError('Use a non-root account on the reference Jetson')
    if (b'nvidia,p3767-0000' not in Path('/proc/device-tree/compatible').read_bytes().split(b'\0')
            or not Path('/etc/nv_tegra_release').read_text().startswith('# R36 (release), REVISION: 5.0,')
            or not Path('/usr/local/cuda/lib64/libcudart.so.12').is_file()):
        raise ValueError('Requalify this board, Jetson Linux or CUDA version first')


def get(port, path, *, timeout=3):
    with LOCAL.open(f'http://127.0.0.1:{port}/{path}', timeout=timeout) as response:
        return json.load(response)


def model_status(root, pid, port, *, timeout=3):
    proc = Path('/proc')/str(pid)
    if pid <= 0 or (proc/'exe').resolve(strict=True) != root/engine.BIN/'llama-server':
        raise ValueError('Unexpected model process')
    maps = (proc/'maps').read_text()
    stock = [engine.BIN + name for name in ('libggml-base.so.1', 'libggml-cpu.so.1',
                                            'libggml.so.1', 'libmtmd.so.1')]
    if not all(str((root/lib).resolve())+'\n' in maps for lib in (*engine.libraries(root, port), *stock)):
        raise ValueError('Wrong model libraries')
    args = (proc/'cmdline').read_bytes().split(b'\0')
    for name, value in [('--host','127.0.0.1'),('--port',str(port)),('--spec-draft-n-max','4'),
                        ('--chat-template-file',str(root/'contracts16/contract.jinja'))]:
        if args.count(name.encode()) != 1 or args[args.index(name.encode())+1] != value.encode():
            raise ValueError('Unexpected serving configuration')
    if get(port,'health',timeout=timeout).get('status') != 'ok':
        raise ValueError('Inference unavailable')
    props = get(port,'props',timeout=timeout)
    if props.get('total_slots') != 1 or props.get('default_generation_settings',{}).get('n_ctx') != 32768:
        raise ValueError('Expected one 32K slot')
    return dict(profile='boost72', context=32768, sleeping=props.get('is_sleeping'))


def idle_seconds(port):
    # Keep the isolated trial's original command and budget.
    return '-1' if port == 8094 and (Path.home()/'.config/ga1a/keep-loaded').is_file() else '600'


def configuration(root, port):
    env = dict(PATH='/usr/local/cuda/bin:/usr/bin:/bin', HOME=str(Path.home()), LANG='C.UTF-8',
               QWEN4_MIXED='1', QWEN4_BUILD='shortlist', GGML_CUDA_GRAPH_CHUNK_SIZE='512',
               # The vendor build has an absolute RUNPATH. Resolve the staged
               # stock dependencies first, after the three tuned directories.
               LD_LIBRARY_PATH=':'.join([*(str((root/name).parent) for name in engine.libraries(root, port)[:3]),
                                        str(root/engine.BIN)]))
    cmd = ['./serve','IQ1_M','0','32768',str(port),'--sleep-idle-seconds',idle_seconds(port),'--temp','0',
           '-b','1024','-ub','1024','--chat-template-file',str(root/'contracts16/contract.jinja'),
           '--spec-ngram-simple-size-n','8','--spec-ngram-simple-size-m','48',
           '-md','models/dflash-Qwen4-35B-A3B-Q8_0.gguf','--spec-type','ngram-simple,draft-dflash2',
           '--spec-draft-n-max','4']
    return cmd, env


@contextmanager
def model(root, own, port):
    if not own:
        if port != 8094:
            raise ValueError('Use the qualified reference port')
        pid = int((root/'logs/server.pid').read_text())
        model_status(root, pid, port)
        yield pid
        return
    if subprocess.run(['pgrep','-x','llama-server'], stdout=subprocess.DEVNULL).returncode != 1:
        raise ValueError('Another model may be active. Leave it running.')
    cmd, env = configuration(root, port)
    child = subprocess.Popen(cmd, cwd=root, env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(150):
            if child.poll() is not None:
                raise RuntimeError('Engine stopped during startup')
            try:
                if get(port,'health').get('status') == 'ok':
                    break
            except OSError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError('Startup timed out')
        model_status(root, child.pid, port)
        yield child.pid
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(40)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def gateway_modules():
    # Legacy chat helpers use sibling imports. Keep their search paths local
    # to initialisation so the source checkout's benchmark modules still resolve.
    original = sys.path[:]
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'chat'))
        import server
        import editor
        return server, editor
    finally:
        sys.path[:] = original


@contextmanager
def gateway(port, state, pid, own):
    server, editor = gateway_modules()
    server.JETSON = f'http://127.0.0.1:{port}/'
    with server.serve(None) as http:
        gate = http.chat.review_gate
        gate.port = port
        key = secrets.token_urlsafe(32)
        with editor.serve(key, model_port=port, gate=gate, idle=False) as api:
            if port == 8094:
                from ga1a_os.live import Live
                api.engine.live = Live(editor, api.engine)
            http.review_link = api.review_link
            access = dict(model_pid=pid, model_port=port, owns_model=own,
                          browser_port=http.server_port, editor_port=api.server_port,
                          browser=http.origin+'/#'+http.key, review=api.review_link,
                          api=f'http://127.0.0.1:{api.server_port}{editor.BASE}', api_key=key)
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            try:
                with NamedTemporaryFile(mode='w', dir=state, delete=False) as f:
                    try:
                        json.dump(access, f)
                        f.flush()
                        os.replace(f.name, state/'access.json')
                    finally:
                        Path(f.name).unlink(missing_ok=True)
                yield
            finally:
                (state/'access.json').unlink(missing_ok=True)
                http.shutdown()
                thread.join()


def serve(root, state, own, port):
    private(state)
    with os.fdopen(os.open(state/'lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), 'r+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        (state/'access.json').unlink(missing_ok=True)
        with model(root, own, port) as pid, gateway(port, state, pid, own):
            print('GA1A ready on loopback. Use access from a private terminal.', flush=True)
            next_check = time.monotonic() + 15
            while (state/'access.json').exists():
                time.sleep(1)
                if time.monotonic() >= next_check:
                    # Waking a sleeping model can block both endpoints during
                    # the first request. Keep the gateway and its session alive.
                    model_status(root, pid, port, timeout=60)
                    next_check = time.monotonic() + 15


def session(state):
    private(state)
    path = state/'access.json'
    info = path.lstat()
    if info.st_uid != os.getuid() or info.st_mode != stat.S_IFREG | 0o600:
        raise ValueError('Invalid session file')
    data = json.loads(path.read_text())
    if data['model_port'] not in (8094, 18094):
        raise ValueError('Unknown model port')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['check','status','serve','access','copy','detach'])
    parser.add_argument('--runtime', type=Path, default=Path.home()/'qwen4')
    parser.add_argument('--state', type=Path, default=STATE)
    parser.add_argument('--dest', type=Path)
    parser.add_argument('--own-engine', action='store_true')
    parser.add_argument('--trial', action='store_true', help='use isolated port 18094 with --own-engine')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.action == 'access':
            if not sys.stdout.isatty():
                parser.error('Run interactively to keep session keys out of logs')
            access = session(args.state)
            ports = (access['browser_port'], access['editor_port'])
            print('ssh -N', *(f'-L 127.0.0.1:{p}:127.0.0.1:{p}' for p in ports), 'jetson')
            for key in ('browser','api','api_key','review'):
                print(key, access[key])
            return
        if args.action == 'detach':
            if session(args.state)['owns_model']:
                parser.error('This instance owns the engine. Stop it from its supervising terminal.')
            (args.state/'access.json').unlink()
            print('Closing the gateway. The external model stays running.')
            return
        check_board()
        root = args.runtime.expanduser().resolve(strict=True)
        if args.action == 'copy':
            if args.dest is None:
                parser.error('copy requires --dest')
            print(engine.stage(root, args.dest))
            return
        engine.verify(root, weights=args.action != 'status')
        if args.action == 'check':
            gateway_modules()
            print('Engine inventory, board checks and gateway imports passed')
        elif args.action == 'status':
            if (args.state/'access.json').exists():
                data = session(args.state)
                print(json.dumps(model_status(root, data['model_pid'], data['model_port'])))
            else:
                print(json.dumps(model_status(root, int((root/'logs/server.pid').read_text()), 8094)))
        else:
            def stop(*_):
                raise KeyboardInterrupt
            signal.signal(signal.SIGTERM, stop)
            signal.signal(signal.SIGHUP, stop)
            serve(root, args.state, args.own_engine, 18094 if args.trial else 8094)
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
