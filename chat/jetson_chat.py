"""Private, in-memory browser chat on the Jetson. Connect from a Mac via SSH."""
import argparse
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()/'.cache/qwen4-browser'
CONTROL = HOME/'control.sock'
SSH = ['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=8','-o','ControlPath=none']
# Send only the browser helper and its imports, never project files or the runtime.
FILES = ['chat/'+name for name in (
    'jetson_chat.py server.py power.py reported_failure.py thinking.py lab.py resident.py '
    'answer_check.py clarification.py early.py shared_work.py model_review.py idle_checks.py '
    'review_transport.py review_session.py idle_review.py project_review.py '
    'index.html preview.html app.css app.js folders.js').split()]
FILES += ['project_context/scope.py','index/retrieval.py','index/semantic.py','memory/project_memory.py']


def bundle():
    data = io.BytesIO()
    with tarfile.open(fileobj=data,mode='w') as archive:
        for name in FILES:
            path = ROOT/name
            if not path.is_file() or path.is_symlink():
                raise ValueError('Missing or linked helper file: '+name)
            content = path.read_bytes()
            entry = tarfile.TarInfo(name)
            entry.size = len(content)
            entry.mode = 0o600
            archive.addfile(entry,io.BytesIO(content))
    return data.getvalue()


def host():
    import server
    with (HOME/'lock').open('a') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return
        CONTROL.unlink(missing_ok=True)
        with socket.socket(socket.AF_UNIX) as control, server.serve(None,power_reader=server.power.local_reader()) as http:
            http.chat.background = True
            control.bind(str(CONTROL))
            control.listen()
            thread = threading.Thread(target=http.serve_forever,daemon=True)
            thread.start()
            try:
                while True:
                    client,_ = control.accept()
                    with client:
                        client.settimeout(3)
                        try:
                            cmd = client.recv(32)
                            if cmd==b'stop':
                                if http.chat.lock.acquire(False):
                                    client.sendall(b'stopped')
                                    return
                                client.sendall(b'busy')
                            elif cmd==b'connect':
                                client.sendall(json.dumps([http.server_port,http.key,ROOT.name]).encode())
                        except OSError:
                            continue
            finally:
                CONTROL.unlink(missing_ok=True)
                http.shutdown()


def control(cmd):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(5)
        sock.connect(str(CONTROL))
        sock.sendall(cmd.encode())
        return sock.makefile('rb').read(1024).decode()


def attach(cmd):
    try:
        return control(cmd)
    except (FileNotFoundError,ConnectionRefusedError):
        if cmd=='stop':
            return 'stopped'
    subprocess.Popen([sys.executable,'-B',__file__,'host'],start_new_session=True,
                     stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(60):
        time.sleep(.1)
        try:
            return control('connect')
        except (FileNotFoundError,ConnectionRefusedError):
            continue
    raise SystemExit('The Jetson chat helper could not start.')


def remote(cmd):
    archive = bundle()
    revision = hashlib.sha256(archive).hexdigest()[:16]
    script = ('set -eu; umask 077; mkdir -p ~/.cache/qwen4-browser; cd ~/.cache/qwen4-browser; '
              'chmod 700 .; mkdir -p '+revision+'; cd '+revision+'; '
              'tar -xf -; exec python3 -B chat/jetson_chat.py '+cmd)
    result = subprocess.run([*SSH,'jetson',script],input=archive,stdout=subprocess.PIPE,check=True,timeout=30)
    return result.stdout.decode().strip(),revision


def matches(port,key):
    # Verify the forwarded listener before opening the private URL.
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                f'http://127.0.0.1:{port}/',timeout=2) as page:
            return page.headers.get('X-Chat-Instance')==hashlib.sha256(key.encode()).hexdigest()
    except OSError:
        return False


def launch():
    info,revision = remote('connect')
    port,key,active = json.loads(info)
    if active!=revision:
        print('Rejoining the running version. Stop it after saving your work to load updated code.')
    def show():
        subprocess.run(['open','-a','Google Chrome',f'http://127.0.0.1:{port}/#{key}'],check=True)
    if matches(port,key):
        show()
        return
    opened = False
    forward = f'127.0.0.1:{port}:127.0.0.1:{port}'
    while True:
        with subprocess.Popen([*SSH,'-N','-o','ExitOnForwardFailure=yes','-o','ServerAliveInterval=5',
                               '-o','ServerAliveCountMax=2','-L',forward,'jetson']) as tunnel:
            try:
                for _ in range(60):
                    if tunnel.poll() is not None:
                        break
                    if matches(port,key):
                        if not opened:
                            show()
                            print('Jetson chat is open. Leave this window running for automatic reconnection.')
                            print('Control-C closes the tunnel. Open Jetson Chat again to rejoin.')
                            opened = True
                        tunnel.wait()
                        break
                    time.sleep(.2)
                if not opened:
                    raise SystemExit('Could not open the private tunnel. Check your SSH connection.')
            finally:
                if tunnel.poll() is None:
                    tunnel.terminate()
        time.sleep(3)
        print('Reconnecting to the Jetson…',flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('launch','connect','host','stop'),nargs='?',default='launch')
    parser.add_argument('--stop',action='store_true',help='End the idle helper and clear its in-memory chat.')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.stop:
            print(remote('stop')[0])
        elif args.command=='host':
            host()
        elif args.command=='launch':
            launch()
        else:
            print(attach(args.command))
    except KeyboardInterrupt:
        pass
    except subprocess.SubprocessError:
        sys.exit('Could not connect to the Jetson. Check SSH and the installed model.')
