"""Workstation SSH peer extension. The reference installation stays unchanged."""
from contextlib import closing, contextmanager, ExitStack
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time


ROOT = Path.home() / 'qwen4'
OWNER = 'ga1a-reference.service'
PORT = 18094
WEIGHTS = {
    'ista96/Qwen4-35B-A3B-GSQ-RCO-IQ2_S-00001-of-00002.gguf':
        'd7d93422aa6c6dc9b98aec2e641f4d623c01345e51a7252056694c794e09af11',
    'ista96/Qwen4-35B-A3B-GSQ-RCO-IQ2_S-00002-of-00002.gguf':
        '7acac59cc1bc60d702b85cb99bee81f9912a011b91e6051f836af5d45f70ad49',
}
CUDA = 'ista129/full/libggml-cuda.so.1'
ENGINE = 'ista130/full/libllama.so.1'
MONITOR = 'tune/monitor.py'
PINS = {
    CUDA: 'ae4a55b91beba44a0c4d359b8488c14d145b7e049ecd5d1b32d0e9526ddbba3e',
    ENGINE: '5e40900912915559d32b05107d0d719c66255d4d5771fae0106443b036442a6e',
    MONITOR: '5b674a45e8acf6aba3e11f3ff7991b6c18cc49229bf8d6bf11ce5343f3a143a9',
}
DRAFT = 'models/dflash-Qwen4-35B-A3B-Q8_0.gguf'
REPAIR_ROUTER = 'ista134/candidate/libllama-server-impl.so'
REPAIR_SHA = '68777b893447df3a6637e03aed063523b9b5cf8df82f3629ce72e9f1d9b834b1'
LONG_ROUTER = 'ista133/candidate/libllama-server-impl.so'
LONG_SHA = 'a5c4779c7e2c31408e065a17934c3ca000d3460a40cea450660454dd935515c9'
LIBS = (CUDA, ENGINE, 'tune/compact/libllama-common.so.1', 'router/r6/libllama-server-impl.so')


class SwitchError(Exception):
    """Safe to display. Never include paths, credentials or subprocess output."""


class RecoveryError(Exception):
    """Stop the peer if the actual serving state is uncertain."""


def checked(*args, timeout=240):
    return subprocess.check_output(args, cwd=ROOT, stdin=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=timeout, text=True).strip()


def service(action):
    checked('systemctl', '--user', action, OWNER)


def other_terminal():
    for proc in Path('/proc').glob('[0-9]*'):
        if proc.name == str(os.getpid()):
            continue
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            args = (proc/'cmdline').read_bytes().split(b'\0')
        except (FileNotFoundError, ProcessLookupError):
            continue
        if (b'ga1a_os.terminal' in args or any(arg.endswith(b'/bin/ga1a') for arg in args)
                or any(b'def run(events, runtime, terminal, typing_preview' in arg for arg in args)):
            return True
    return False


def check_idle(runtime, pid, *, gateway):
    busy = 'Jetson in use. Finish other chats, games, browser and editor sessions first.'
    if (checked('pgrep', '-x', 'llama-server') != str(pid)
            or int((ROOT/'logs/server.pid').read_text()) != pid or other_terminal()
            or checked('ss', '-lntH', 'sport = :18094')):
        raise SwitchError(busy)
    ports = [8094]
    if gateway:
        service('is-active')
        info = runtime.session(runtime.STATE)
        if info['owns_model'] or info['model_pid'] != pid or info['model_port'] != 8094:
            raise SwitchError('ISTA requires the attached reference gateway.')
        ports.extend([info['browser_port'], info['editor_port']])
    if any(checked('ss', '-ntH', 'state', 'established', 'sport = :'+str(p)) for p in ports):
        raise SwitchError(busy)
    if runtime.model_status(ROOT, pid, 8094)['sleeping'] is not False:
        raise SwitchError('Wake Qwen4 before switching.')
    slot, = runtime.get(8094, 'slots')
    if slot['is_processing'] is not False or slot['n_ctx'] != 32768:
        raise SwitchError(busy)


def verify_files(engine):
    engine.verify(ROOT, weights=False)
    if engine.PREVIEW not in engine.libraries(ROOT, 8094):
        raise SwitchError('ISTA requires the reference boost72 and r88 installation.')
    for name, pin in PINS.items():
        path = ROOT/name
        if not path.is_file() or not path.resolve(strict=True).is_relative_to(ROOT) or engine.digest(path) != pin:
            raise SwitchError('ISTA build verification failed. Keep using Qwen4.')


def identity(weights):
    result = {}
    for name, pin in weights.items():
        path = ROOT/name
        if not path.is_file() or not path.resolve(strict=True).is_relative_to(ROOT):
            raise SwitchError('Missing model files. Keep using Qwen4.')
        s = path.stat()
        result[name] = [pin, s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]
    return result


# Run inside the same one-second resource guard as the model. hashlib uses
# the board's accelerated OpenSSL implementation for these large shards.
VERIFY = """
import hashlib, json, sys
from pathlib import Path
for name, pin in json.loads(Path(sys.argv[1]).read_text()).items():
    digest = hashlib.sha256()
    with open(name, 'rb') as stream:
        for block in iter(lambda: stream.read(4 << 20), b''):
            digest.update(block)
    if digest.hexdigest() != pin:
        raise SystemExit(1)
"""


def verify_weights(runtime, weights, work):
    # Cache only verified file identities in the private owner state directory.
    stamp = runtime.STATE/'ista-weights.json'
    before = identity(weights)
    data = json.dumps(before, sort_keys=True)
    if not stamp.is_symlink() and stamp.is_file() and stamp.read_text() == data:
        return before
    print('  Checking both sets of weights. The first switch takes longer.', flush=True)
    manifest = work/'weights.json'
    manifest.write_text(json.dumps(weights))
    checked(sys.executable, '-IB', MONITOR, str(work/'check.csv'),
            sys.executable, '-IB', '-c', VERIFY, str(manifest), timeout=360)
    if identity(weights) != before:
        raise SwitchError('Model files changed during verification.')
    with tempfile.NamedTemporaryFile(dir=runtime.STATE, mode='w', delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name, stamp)
    return before


# File-backed experts on three large layers free room for the full-precision
# cache. These original settings are also the fallback on older installations.
# Keep "short" on the wire for the original 512-token profile and old clients.
ISTA_BUDGETS = {'off': 0, 'short': 512, 'deep': 4096, 'ultra': 8192}


def thinking_label(mode):
    return 'Standard' if mode == 'short' else mode.title()


def ista_limits(context, mode):
    if mode == 'quick':
        mode = 'off'
    if mode not in ISTA_BUDGETS:
        raise SwitchError('Use /think quick, standard, deep, ultra or off for ISTA.')
    budget = ISTA_BUDGETS[mode]
    # Standard retains its original answer cap. Deep matches the 32K study.
    reply = 1024 if budget <= 512 else budget + 1024
    if context <= reply:
        raise SwitchError('Ultra requires /model ista32. Switch to 32K first.')
    return budget, reply

# Same three file-backed expert layers on both long profiles.
LONG_PLACEMENT = ('-ot', r'^blk[.](33|38|39)[.]ffn_(up|down|gate|gate_up)_exps[.]weight$=CPU')
ISTA_PROFILES = {
    'ista': (8192, ('--ctx-checkpoints', '1')),
    'ista32': (32768, (*LONG_PLACEMENT, '--ctx-checkpoints', '0')),
    'ista64': (65536, (*LONG_PLACEMENT, '--ctx-checkpoints', '2', '-ctk', 'q8_0', '-ctv', 'q8_0')),
}


def launch_settings(profile, engine):
    context, options = ISTA_PROFILES[profile]
    if profile == 'ista64':
        router = ROOT/REPAIR_ROUTER
        if not router.is_file() or router.resolve(strict=True) != router or engine.digest(router) != REPAIR_SHA:
            raise SwitchError('ISTA 64K requires the verified repair router.')
        return context, options, 256, (*LIBS[:-1], REPAIR_ROUTER)
    if profile == 'ista32':
        for name, pin in ((REPAIR_ROUTER, REPAIR_SHA), (LONG_ROUTER, LONG_SHA)):
            router = ROOT/name
            if not os.path.lexists(router):
                continue
            if not router.is_file() or router.resolve(strict=True) != router or engine.digest(router) != pin:
                raise SwitchError('Unverified ISTA long-context router. Check the installation.')
            return context, (*options[:-1], '2'), 512, (*LIBS[:-1], name)
    return context, options, 128, LIBS


def ista_command(work, context, options=(), *, batch=128, libraries=LIBS):
    model, ple = WEIGHTS
    binary = ROOT/'llama.cpp/build/bin'
    cmd = [sys.executable, '-IB', MONITOR, str(work/'monitor.csv'), str(binary/'llama-server'),
           '-m', str(ROOT/model), '--ple', str(ROOT/ple), '-lm', 'mmap', '-lzm', 'on',
           '-ngl', '999', '-fit', 'off', '-fa', 'on', '-c', str(context), '-np', '1',
           '-b', str(batch), '-ub', str(batch), '--jinja', '--reasoning', 'off', '--cache-ram', '0',
           '--alias', 'qwen4', '--host', '127.0.0.1', '--port', str(PORT),
           '--api-key-file', str(work/'key'), '--temp', '0', '--min-p', '0.01',
           '--presence-penalty', '1.5', '--chat-template-file', str(ROOT/'contracts16/contract.jinja'),
           '--spec-ngram-simple-size-n', '8', '--spec-ngram-simple-size-m', '48',
           '-md', str(ROOT/DRAFT), '--spec-type', 'ngram-simple,draft-dflash2',
           '--spec-draft-n-max', '4', *options]
    paths = [str((ROOT/lib).parent) for lib in libraries] + ['/usr/local/cuda/lib64', str(binary)]
    env = dict(HOME=str(Path.home()), LANG='C.UTF-8', PATH='/usr/local/cuda/bin:/usr/bin:/bin',
               GGML_CUDA_GRAPH_CHUNK_SIZE='512', LD_LIBRARY_PATH=':'.join(paths))
    return cmd, env


class Ista:
    def __init__(self, child, key, terminal, context=ISTA_PROFILES['ista'][0], libraries=LIBS):
        self.libraries = libraries
        self.can_repair = context in (32768, 65536) and libraries[-1] == REPAIR_ROUTER
        self.can_reuse = (context == 32768 and libraries[-1] == LONG_ROUTER) or self.can_repair
        self.can_pair = self.can_repair or (context == 8192 and libraries == LIBS)
        self.last_scope = None
        self.context = context
        self.child, self.key, self.terminal = child, key, terminal

    @contextmanager
    def http(self, path, body=None, *, preview=None):
        if self.child.poll() is not None:
            raise SwitchError('ISTA stopped. Return to Qwen4.')
        with closing(HTTPConnection('127.0.0.1', PORT, timeout=480 if body else 3)) as conn:
            headers = {'Authorization':'Bearer '+self.key, 'Content-Type':'application/json'}
            if preview is not None:
                conn.connect()
                preview.attach(conn.sock)
            conn.request('POST' if body else 'GET', path, json.dumps(body) if body else None, headers)
            with conn.getresponse() as reply:
                if path == '/health' and reply.status == 503:
                    raise OSError('Model loading')
                if reply.status != 200:
                    raise SwitchError(f'ISTA rejected a request (HTTP {reply.status}). Try /status.')
                yield reply

    def ready(self):
        for _ in range(180):
            try:
                with self.http('/health') as response:
                    if json.load(response)['status'] == 'ok':
                        break
            except OSError:
                pass
            time.sleep(1)
        else:
            raise SwitchError('ISTA took too long to load.')
        pid = int(checked('pgrep', '-x', 'llama-server'))
        proc = Path('/proc')/str(pid)
        maps = (proc/'maps').read_text()
        # Orin's kernel exposes PPid without the optional task/children file.
        parent = next(line.split()[1] for line in (proc/'status').read_text().splitlines()
                      if line.startswith('PPid:'))
        if (int(parent) != self.child.pid
                or any(str((ROOT/name).resolve())+'\n' not in maps for name in (*self.libraries, *WEIGHTS, DRAFT))):
            raise SwitchError('Unexpected ISTA process or libraries.')
        with self.http('/slots') as response:
            slot, = json.load(response)
        if slot['n_ctx'] != self.context or slot['is_processing'] is not False:
            raise SwitchError('Unexpected ISTA slot.')
        history = []
        self.answer(history, 'What is 3 plus 4? Reply with the digit only.', 'short', quiet=True)
        if history[-1]['content'].strip() != '7':
            raise SwitchError('ISTA failed its startup check.')

    def transport(self, info, path, body, *, scope=None, repair=None, preview=None):
        mode = body.get('ga1a_thinking', 'off')
        budget, reply = ista_limits(self.context, mode)
        if scope == 'create':
            reply = budget + (8192 if self.context in (32768, 65536) else 3072)
        payload = dict(model='qwen4', messages=body['messages'], temperature=0, seed=1,
                       presence_penalty=1.5, max_tokens=reply, cache_prompt=False, stream=True,
                       qwen4_mode='coding', chat_template_kwargs=dict(enable_thinking=bool(budget)))
        if budget:
            payload['reasoning_budget_tokens'] = budget
        endpoint = '/v1/chat/completions'
        options = {'preview': preview} if preview is not None else {}
        with self.http(endpoint+'/input_tokens', dict(payload, stream=False), **options) as response:
            count = json.load(response)['input_tokens']
        limit = self.context - payload['max_tokens']
        if type(count) is not int or count <= 0:
            raise SwitchError('Could not verify the ISTA input size.')
        if count > limit:
            hint = 'Please shorten the input or use /new.'
            if self.context == 8192 and count <= ISTA_PROFILES['ista32'][0] - reply:
                hint = 'Use /model ista32 to keep this chat, shorten the input or use /new.'
            elif budget > 512 and count <= self.context - 1024:
                hint = 'Use /think standard to keep more input, or shorten the input.'
            raise SwitchError(f'ISTA input uses {count:,} tokens. Limit {limit:,} with '
                              f'{reply:,} reserved for replies. {hint}')
        # Pair and standalone requests have separate limits and cache scopes.
        if repair == 'pair':
            if (scope != 'pair' or not budget or len(body['messages']) != 1
                    or not self.can_pair):
                raise SwitchError('Pair requires the verified ISTA 8K, 32K or 64K repair build and thinking enabled.')
            payload['presence_penalty'] = 0.0
        elif repair in ('auto', 'standalone'):
            if (self.can_repair and scope == 'chat' and budget
                    and count <= 2048 and len(body['messages']) == 1):
                payload['presence_penalty'] = 0.0
            elif repair == 'standalone':
                raise SwitchError('Use /repair with thinking enabled on ISTA 32K or 64K and up to 2,048 input tokens.')
        # Always send the complete verified request. The engine alone decides
        # which rendered tokens match. Never share a slot prefix across tools.
        eligible = self.can_reuse and count > 2048 and scope is not None
        payload['cache_prompt'] = eligible and self.last_scope == scope
        self.last_scope = None
        self.pending_scope = scope if eligible else None
        with self.http(endpoint, payload, **options) as response:
            yield from response

    def answer(self, history, prompt, thinking, *, quiet=False, repair=None, create=False):
        budget, _ = ista_limits(self.context, thinking)

        def send(info, path, body):
            # The installed terminal understands off/short/full only. Pass the
            # selected ISTA mode to our own transport without changing Qwen4.
            body['ga1a_thinking'] = thinking
            scope = 'project' if quiet else 'chat'
            if create:
                scope = 'create'
            elif quiet and repair == 'pair':
                scope = 'pair'
            return self.transport(info, path, body, scope=scope, repair=repair)
        self.pending_scope = None
        self.terminal.answer(None, history, prompt, thinking='short' if budget else 'off',
                             transport=send, plain=quiet)
        # terminal.answer returns on [DONE] without exhausting the generator.
        # Only a complete visible reply can become a reuse candidate.
        self.last_scope = self.pending_scope


@contextmanager
def running_ista(work, terminal, context, options=(), *, log=subprocess.DEVNULL, batch=128, libraries=LIBS, guard=None):
    key = secrets.token_hex(32)
    (work/'key').write_text(key+'\n')
    cmd, env = ista_command(work, context, options, batch=batch, libraries=libraries)
    if guard is not None:
        cmd[2:3] = [str(guard), MONITOR]
    child = subprocess.Popen(cmd, cwd=ROOT, env=env, start_new_session=True, stdin=subprocess.DEVNULL,
                             stdout=log, stderr=log)
    try:
        model = Ista(child, key, terminal, context, libraries)
        from contextlib import redirect_stdout
        from io import StringIO
        with redirect_stdout(StringIO()):
            model.ready()
        yield model
    finally:
        if child.poll() is None:
            child.terminate()
            child.wait(35)


def restore_owner(runtime, lock):
    from ga1a_os import smoke
    try:
        checked('cmp', 'profile', 'profile.boost72')
        checked('sha256sum', '--quiet', '-c', 'boost72.sha256')
        checked('./qwen4', 'start')
        lock.close()
        service('start')
        for _ in range(150):
            if (runtime.STATE/'access.json').is_file():
                break
            time.sleep(1)
        pid = int((ROOT/'logs/server.pid').read_text())
        info = runtime.session(runtime.STATE)
        if (info['model_pid'] != pid or info['owns_model'] or info['model_port'] != 8094
                or runtime.model_status(ROOT, pid, 8094)['sleeping'] is not False):
            raise ValueError('Owner mismatch')
        smoke.check(runtime.STATE)
    except Exception as exc:
        raise RecoveryError('Qwen4 recovery unconfirmed. Check ga1a doctor before continuing.') from exc


@contextmanager
def pause_owner(runtime, *, handoff=None):
    import fcntl
    from ga1a_os import engine, smoke
    runtime.check_board()
    with (ROOT/'runs/lock').open('a') as lock, tempfile.TemporaryDirectory(dir=ROOT/'runs') as folder:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SwitchError('Jetson busy with another model session.') from None
        pid = int((ROOT/'logs/server.pid').read_text())
        check_idle(runtime, pid, gateway=True)
        verify_files(engine)
        weights = {k:v for k,v in engine.entries().items() if k.startswith('models/')}
        weights.update(WEIGHTS)
        before = verify_weights(runtime, weights, Path(folder))
        smoke.check(runtime.STATE)
        check_idle(runtime, pid, gateway=True)
        print('  Checks passed. Pausing the gateway and loading ISTA…', flush=True)
        transferred = False
        try:
            service('stop')
            check_idle(runtime, pid, gateway=False)
            checked('./qwen4', 'stop')

            def check_stopped():
                if (subprocess.run(['pgrep','-x','llama-server'], stdout=subprocess.DEVNULL).returncode != 1
                        or identity(weights) != before or checked('ss', '-lntH', 'sport = :18094')):
                    raise SwitchError('Another model started or weights changed.')
                verify_files(engine)

            yield Path(folder), check_stopped
            if handoff:
                check_stopped()
                lock.close()
                handoff()
                transferred = True
        finally:
            if not transferred:
                if lock.closed:
                    # Another owner could have claimed the board during handoff.
                    with (ROOT/'runs/lock').open('a') as recovery:
                        fcntl.flock(recovery, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        check_stopped()
                        restore_owner(runtime, recovery)
                else:
                    restore_owner(runtime, lock)


@contextmanager
def ista_session(runtime, terminal):
    """Keep the exclusive owner lease while changing the size of an ISTA chat."""
    from ga1a_os import engine
    with pause_owner(runtime) as (folder, check_stopped), ExitStack() as active:
        def load(profile):
            active.close()
            check_stopped()
            context, options, batch, libraries = launch_settings(profile, engine)
            work = active.enter_context(tempfile.TemporaryDirectory(dir=folder))
            return active.enter_context(running_ista(Path(work), terminal, context, options,
                                                     batch=batch, libraries=libraries))

        yield load
