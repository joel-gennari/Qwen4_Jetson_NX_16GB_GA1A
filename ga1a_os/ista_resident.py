"""Private reference-board owner, independent of the signed boost72 release."""
from contextlib import contextmanager, ExitStack
import fcntl
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    # Run with -I from the separately staged add-on. Only use the signed
    # installation for the common engine, inventory and recovery helpers.
    sys.path.insert(0, str(Path.home()/'.local/share/ga1a-os/current'))
    import ga1a_os
    ga1a_os.__path__.insert(0, str(HERE))
    sys.path.insert(0, str(HERE.parent))

from ga1a_os import engine, headless as h, ista_session as s, terminal

UNIT = 'ga1a-ista.service'
DEFAULT = 'ista64'
CONTEXT = 65536
SLOT = 'ista-slot'
SWITCH = 'ista-switch'


@contextmanager
def lock(path, shared=False):
    with os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), 'r+') as handle:
        try:
            fcntl.flock(handle, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        except BlockingIOError:
            raise s.SwitchError('Jetson busy. Finish other sessions or requests first.') from None
        yield handle


@contextmanager
def slot():
    # A new holder invalidates the previous terminal's cached tool scope,
    # including when an API request intervenes between two chat turns.
    with ExitStack() as stack:
        try:
            handle = stack.enter_context(lock(h.STATE/SLOT))
        except s.SwitchError:
            yield False
            return
        previous = handle.read()
        current = secrets.token_hex(16)
        handle.seek(0)
        handle.write(current)
        handle.truncate()
        handle.flush()
        yield previous, current


def publish(info):
    with tempfile.NamedTemporaryFile(mode='w', dir=h.STATE, delete=False) as tmp:
        json.dump(info, tmp)
    os.replace(tmp.name, h.STATE/'access.json')


def settings(work, profile='ista32'):
    # Historical isolated studies request the verified FP16 base options here.
    # The service names its resident profile explicitly.
    if profile not in ('ista32', DEFAULT):
        raise s.SwitchError('Unsupported resident profile.')
    s.verify_files(engine)
    s.checked('cmp', 'profile', 'profile.boost72')
    weights = {k:v for k,v in engine.entries().items() if k.startswith('models/')}
    s.verify_weights(h, dict(weights, **s.WEIGHTS), work)
    context, options, batch, libraries = s.launch_settings(profile, engine)
    expected = (CONTEXT, 256) if profile == DEFAULT else (32768, 512)
    if libraries[-1] != s.REPAIR_ROUTER or (context, batch) != expected:
        raise s.SwitchError('Resident ISTA requires the verified repair router.')
    return context, options, batch, libraries


def environment_clear():
    if (subprocess.run(['pgrep', '-x', 'llama-server'], stdout=subprocess.DEVNULL).returncode != 1
            or any(s.checked('ss', '-lntH', 'sport = :'+str(port)) for port in (8094, s.PORT))):
        raise s.SwitchError('Another server is active.')


def ready():
    address = os.environ['NOTIFY_SOCKET']
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as notify:
        notify.sendto(b'READY=1', '\0'+address[1:] if address.startswith('@') else address)


def serve():
    from ga1a_os.ista_gateway import gateway
    h.check_board()
    h.private(h.STATE)
    work = Path(os.environ['RUNTIME_DIRECTORY'])
    h.private(work)
    access = h.STATE/'access.json'
    with lock(s.ROOT/'runs/lock'), lock(h.STATE/'lock'):
        environment_clear()
        access.unlink(missing_ok=True)
        context, options, batch, libraries = settings(work, DEFAULT)
        environment_clear()
        with s.running_ista(work, terminal, context, options, batch=batch, libraries=libraries,
                            guard=HERE/'ista_guard.py') as model:
            pid = int(s.checked('pgrep', '-x', 'llama-server'))
            key = secrets.token_urlsafe(32)
            with gateway(model, key, slot) as port:
                publish(dict(profile=DEFAULT, context=context, model_port=s.PORT,
                             model_pid=pid, owner_pid=os.getpid(), owns_model=True,
                             editor_port=port, api_key=key, api=f'http://127.0.0.1:{port}/ga1a/v1'))
                try:
                    probe()
                    ready()
                    while model.child.poll() is None and access.is_file():
                        time.sleep(1)
                    # Do not repeatedly restart after a thermal or RAM guard trip.
                    raise SystemExit(75)
                finally:
                    access.unlink(missing_ok=True)


def probe():
    info = h.session(h.STATE)
    if (info.get('profile') != DEFAULT or info['context'] != CONTEXT
            or info['model_port'] != s.PORT or info['owns_model'] is not True
            or s.checked('pgrep', '-x', 'llama-server') != str(info['model_pid'])):
        raise s.SwitchError('Resident ISTA unavailable. Check the owner service.')
    models = json.loads(b''.join(terminal.request(info, '/models')))
    if not any(m['id'] == DEFAULT for m in models['data']):
        raise s.SwitchError('ISTA gateway identity mismatch.')
    return info


def unit(action):
    return s.checked('systemctl', '--user', action, UNIT, timeout=650)


class Process:
    """Bind the peer to one service generation, even if systemd restarts it."""
    def __init__(self, pid):
        self.pid = pid
        self.stat = Path('/proc')/str(pid)/'stat'
        self.start = self.stat.read_text().rsplit(')', 1)[1].split()[19]

    def poll(self):
        try:
            fields = self.stat.read_text().rsplit(')', 1)[1].split()
            if fields[0] != 'Z' and fields[19] == self.start:
                return None
        except (IndexError, OSError):
            pass
        return 1


class Resident(s.Ista):
    generation = None

    def transport(self, *args, **kwargs):
        with slot() as token:
            if not token:
                raise s.SwitchError('ISTA is busy. Try again after the current request.')
            previous, current = token
            if previous != self.generation:
                self.last_scope = None
            self.generation = current
            yield from super().transport(*args, **kwargs)


def attach():
    info = probe()
    if s.checked('systemctl', '--user', 'show', '-p', 'MainPID', '--value', UNIT) != str(info['owner_pid']):
        raise s.SwitchError('Unexpected ISTA owner.')
    key = (Path('/run/user')/str(os.getuid())/'ga1a-ista/key').read_text().strip()
    model = Resident(Process(info['model_pid']), key, terminal, CONTEXT, (*s.LIBS[:-1], s.REPAIR_ROUTER))
    with model.http('/health') as reply:
        if json.load(reply)['status'] != 'ok':
            raise s.SwitchError('ISTA is not ready.')
    with model.http('/slots') as reply:
        slot_info, = json.load(reply)
        if slot_info['n_ctx'] != CONTEXT:
            raise s.SwitchError('Unexpected resident context.')
    return model


def start():
    # An intentional switch is independent of the automatic restart budget.
    # systemd can garbage collect an inactive unit. In that case the
    # counter is already gone and reset-failed exits nonzero.
    try:
        unit('reset-failed')
    except subprocess.CalledProcessError:
        pass
    try:
        unit('start')
        attach()
    except Exception:
        unit('stop')
        raise


def migrate():
    with s.pause_owner(h, handoff=start):
        pass


def stop_idle():
    with lock(h.STATE/SLOT):
        model = attach()
        info = probe()
        with model.http('/slots') as reply:
            slot_info, = json.load(reply)
        if (slot_info['is_processing'] is not False or slot_info['n_ctx'] != CONTEXT
                or s.other_terminal() or any(s.checked('ss', '-ntH', 'state', 'established',
                    'sport = :'+str(p)) for p in (s.PORT, info['editor_port']))):
            raise s.SwitchError('Finish other chats, games and API requests before switching.')
        unit('stop')


def original():
    with lock(s.ROOT/'runs/lock') as lease:
        environment_clear()
        s.restore_owner(h, lease)


@contextmanager
def temporary(profile):
    if profile not in ('qwen4', 'ista', 'ista32'):
        raise s.SwitchError('Unknown temporary profile.')
    stop_idle()
    try:
        if profile == 'qwen4':
            original()
            try:
                yield None
            finally:
                migrate()
        else:
            with lock(s.ROOT/'runs/lock'), tempfile.TemporaryDirectory(dir=s.ROOT/'runs') as folder:
                environment_clear()
                settings(Path(folder), DEFAULT)
                context, options, batch, libraries = s.launch_settings(profile, engine)
                with s.running_ista(Path(folder), terminal, context, options,
                                    batch=batch, libraries=libraries) as model:
                    yield model
    finally:
        if profile != 'qwen4':
            start()


class Controller:
    """Readers share a warm server. A temporary override requires sole ownership."""
    def __init__(self):
        self.sessions = ExitStack()
        self.override = ExitStack()
        self.reader = None
        self.active = False

    default = DEFAULT

    def select(self, profile):
        if DEFAULT not in s.ISTA_PROFILES:
            raise s.SwitchError('Update the workstation before switching a 64K resident.')
        if self.reader is None:
            self.reader = self.sessions.enter_context(lock(h.STATE/SWITCH, shared=True))
        # After a disconnected temporary Qwen4 session, wait for any
        # editor clients to finish before trying to reclaim the board.
        recovering = h.session(h.STATE).get('model_port') == 8094 if not self.active else False
        if profile != DEFAULT or recovering:
            try:
                fcntl.flock(self.reader, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                self.sessions.close()
                self.reader = None
                raise s.SwitchError('Close other workstations before switching models.') from None
        try:
            self.override.close()
            self.active = False
            if recovering:
                migrate()
            if profile == DEFAULT:
                fcntl.flock(self.reader, fcntl.LOCK_SH)
                return attach()
            model = self.override.enter_context(temporary(profile))
            self.active = True
            return model
        except Exception as exc:
            raise s.RecoveryError('Model change unconfirmed. Check ga1a doctor and reopen.') from exc

    def close(self):
        try:
            self.override.close()
        finally:
            self.sessions.close()


def main(action):
    h.check_board()
    h.private(h.STATE)
    if action == 'serve':
        def stop(*_):
            raise SystemExit(0)
        signal.signal(signal.SIGTERM, stop)
        serve()
    elif action == 'check':
        with tempfile.TemporaryDirectory(dir=s.ROOT/'runs') as folder:
            settings(Path(folder), DEFAULT)
            s.check_idle(h, int((s.ROOT/'logs/server.pid').read_text()), gateway=True)
    elif action in ('migrate', 'rollback'):
        with lock(h.STATE/SWITCH):
            if action == 'migrate':
                migrate()
            else:
                stop_idle()
                original()
    elif action == 'ask':
        terminal.ask(h, max_kib=256)
    elif action == 'access' and sys.stdout.isatty():
        info = probe()
        print(info['api'], info['api_key'], sep='\n')
    elif action == 'status':
        info = probe()
        attach()
        print('ISTA 64K ready · PID', info['model_pid'], '· authenticated loopback gateway')
    else:
        raise SystemExit('Use check, migrate, status, ask, access (private TTY) or rollback.')


if __name__ == '__main__':
    try:
        main(*sys.argv[1:])
    except Exception as exc:
        sys.exit('ISTA operation failed ('+type(exc).__name__+'). Check the owner service.')
