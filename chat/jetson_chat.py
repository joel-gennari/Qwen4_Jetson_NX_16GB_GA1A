"""Private, in-memory browser chat on the Jetson. Connect from a Mac via SSH."""
import argparse
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()/'.cache/qwen4-browser'
# The package directory is named after the exact helper and browser bytes.
# Older launchers shared control.sock across versions. Leave that session intact.
CONTROL = HOME/(ROOT.name+'.sock')
SESSION = re.compile(r'[0-9a-f]{16}|legacy')
SSH = ['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=8','-o','ControlPath=none']
# Send only the browser helper and its imports, never project files or the runtime.
FILES = ['chat/'+name for name in (
    'jetson_chat.py server.py power.py reported_failure.py thinking.py lab.py resident.py '
    'answer_check.py clarification.py early.py shared_work.py specialists.py design_route.py model_review.py idle_checks.py '
    'boost_request.py review_transport.py review_session.py idle_review.py project_review.py '
    'index.html preview.html app.css app.js folders.js documents.js').split()]
FILES += ['quality/calculation51/calculator.py','quality/calculation51/solve.py',
          'project_context/scope.py','index/retrieval.py','index/semantic.py','memory/project_memory.py']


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
    with CONTROL.with_suffix('.lock').open('a') as lock:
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


def control(cmd,path=CONTROL):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(5)
        sock.connect(str(path))
        sock.sendall(cmd.encode())
        return sock.makefile('rb').read(1024).decode()


def sessions():
    for path in sorted(HOME.glob('*.sock')):
        name = 'legacy' if path.name=='control.sock' else path.stem
        if not SESSION.fullmatch(name) or not path.is_socket():
            continue
        try:
            control('connect',path)
        except (FileNotFoundError,ConnectionRefusedError):
            continue
        yield name+(' (current)' if path==CONTROL else '')


def attach(cmd,session=None):
    path = CONTROL if not session else HOME/('control.sock' if session=='legacy' else session+'.sock')
    try:
        return control(cmd,path)
    except (FileNotFoundError,ConnectionRefusedError):
        if cmd=='stop':
            return 'No matching chat is running. Use --list to see other sessions.'
        if session:
            raise SystemExit('That chat is no longer running. Use --list to see available sessions.')
    subprocess.Popen([sys.executable,'-B',__file__,'host'],start_new_session=True,
                     stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(60):
        time.sleep(.1)
        try:
            return control('connect')
        except (FileNotFoundError,ConnectionRefusedError):
            continue
    raise SystemExit('The Jetson chat helper could not start.')


def remote(cmd,session=None):
    archive = bundle()
    revision = hashlib.sha256(archive).hexdigest()[:16]
    if session:
        if not SESSION.fullmatch(session):
            raise ValueError('Invalid chat session.')
        cmd += ' --session '+session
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


def launch(session=None):
    info,revision = remote('connect',session)
    port,key,active = json.loads(info)
    if session!='legacy' and active!=(session or revision):
        raise SystemExit('Chat version mismatch. No tab opened. Relaunch Jetson Chat.')
    print('Jetson chat session:',session or revision)
    if not session:
        print('For chats from earlier versions, run ./"Jetson Chat.command" --list')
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
                            print('Control-C closes the tunnel. Rejoin this chat with '
                                  './"Jetson Chat.command" --session '+(session or revision))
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
    parser.add_argument('command',choices=('launch','connect','host','stop','sessions'),nargs='?',default='launch')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--stop',action='store_true',help='End the selected idle helper and clear its in-memory chat.')
    action.add_argument('--list',action='store_true',help='List running chat versions without showing private links.')
    parser.add_argument('--session',help='Rejoin or stop an existing session from --list.')
    args = parser.parse_args()
    if args.session is not None and (args.list or not SESSION.fullmatch(args.session)):
        parser.error('Choose a session from --list.')
    os.umask(0o077)
    try:
        if args.list:
            print(remote('sessions')[0] or 'No chats running.')
        elif args.stop:
            print(remote('stop',args.session)[0])
        elif args.command=='sessions':
            print('\n'.join(sessions()))
        elif args.command=='host':
            host()
        elif args.command=='launch':
            launch(args.session)
        else:
            print(attach(args.command,args.session))
    except KeyboardInterrupt:
        pass
    except subprocess.SubprocessError:
        sys.exit('Could not connect to the Jetson. Check SSH and the installed model.')
