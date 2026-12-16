"""Local single-owner module pilot. The only adapter is a bounded gzip export."""
import argparse
from contextlib import contextmanager
import fcntl
import gzip
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import secrets
import shutil
import stat
import sys
from tempfile import NamedTemporaryFile

MIB = 1024 ** 2
MODULE = dict(name='gzip', version=1, operation='compress one file', max_bytes=MIB,
              check='lossless gzip round trip', peak_mib=32, scratch_mib=8,
              access='read approved input, create one new .gz beside it')


def require(test, reason):
    if not test:
        raise ValueError(reason)


def query(endpoint):
    conn = HTTPConnection('127.0.0.1', 8094, timeout=2)
    try:
        conn.request('GET', endpoint)
        response = conn.getresponse()
        require(response.status == 200, 'model state unavailable')
        return json.loads(response.read(2 * MIB))
    finally:
        conn.close()


def idle():
    props = query('/props')
    require(isinstance(props, dict) and type(props.get('is_sleeping')) is bool,
            'unknown model state')
    if props['is_sleeping']:
        return True  # /slots can wake a sleeping model.
    slots = query('/slots')
    return (isinstance(slots, list) and len(slots) == 1 and isinstance(slots[0], dict)
            and slots[0].get('is_processing') is False)


def resources(folder):
    require(idle(), 'model slot busy or unknown')
    ram, = [int(line.split()[1]) // 1024 for line in Path('/proc/meminfo').read_text().splitlines()
            if line.startswith('MemAvailable:') and line.endswith(' kB')]
    require(ram >= 1200 + MODULE['peak_mib'], 'insufficient available RAM')
    temps = {}
    for node in Path('/sys/class/thermal').glob('thermal_zone*/type'):
        sensor = node.read_text().strip().split('-')[0]
        if sensor in ('cpu', 'gpu', 'tj', 'soc0', 'soc1', 'soc2'):
            temp = int(node.with_name('temp').read_text())
            require(0 < temp < 75000, 'temperature missing or too high')
            temps[sensor] = temp
    require({'cpu', 'gpu', 'tj'} <= temps.keys(), 'missing thermal sensors')
    require(shutil.disk_usage(folder).free >= MODULE['scratch_mib'] * MIB,
            'insufficient disk space')


def outside_git(folder):
    require(not any((p / '.git').exists() for p in (folder, *folder.parents)),
            'use a private directory outside Git')


@contextmanager
def lock(path, exclusive=False):
    with os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), 'rb+') as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | (fcntl.LOCK_NB if exclusive else 0))
        except BlockingIOError:
            raise ValueError('another job is active') from None
        yield


def save(state, record):
    with NamedTemporaryFile(dir=state, mode='w', delete=False) as f:
        temp = Path(f.name)
        try:
            json.dump(record, f)
            f.flush()
            os.fsync(f.fileno())
            os.replace(temp, state / 'record.json')
        finally:
            temp.unlink(missing_ok=True)
    fd = os.open(state, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def load(state):
    file = state / 'record.json'
    if not file.exists():
        return dict(module=MODULE, access='absent', job=None)
    record = json.loads(file.read_text())
    require(record['module'] == MODULE, 'module changed, review the prior record')
    return record


def read_input(folder, name):
    fd = os.open(folder / name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as f:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid(), 'need an owned file')
        data = f.read(MODULE['max_bytes'] + 1)
    require(len(data) <= MODULE['max_bytes'], 'file too large')
    return data


def scope(folder, src, dst):
    outside_git(folder)
    info = folder.stat()
    require(info.st_uid == os.getuid() and not info.st_mode & 0o022, 'untrusted workspace')
    require(not os.path.lexists(folder / dst), 'destination already exists')
    data = read_input(folder, src)
    return dict(directory=str(folder), identity=[info.st_dev, info.st_ino],
                source=src, destination=dst, digest=sha256(data).hexdigest()), data


def approve(state, src, dst):
    src, dst = Path(src), Path(dst)
    folder = src.parent.resolve(strict=True)
    require(folder == dst.parent.resolve(strict=True) and src.name and dst.name.endswith('.gz'),
            'choose a new .gz file beside the input')
    require(folder != state and state not in folder.parents
            and folder.stat().st_dev == state.stat().st_dev,
            'use a separate workspace on the state volume')
    approved, _ = scope(folder, src.name, dst.name)
    return dict(id=secrets.token_hex(12), status='approved', scope=approved)


def check_input(approved):
    folder = Path(approved['directory'])
    require(folder.resolve(strict=True) == folder, 'workspace changed')
    now, data = scope(folder, approved['source'], approved['destination'])
    require(now == approved, 'approved input or workspace changed')
    return data


def active(record, job_id):
    job = record['job']
    require(record['access'] == 'enabled' and job and job['id'] == job_id
            and job['status'] in ('approved', 'running'), 'no matching active approval')
    return job


def run(state, job_id):
    with lock(state / 'executor.lock', exclusive=True):
        with lock(state / 'state.lock'):
            record = load(state)
            job = active(record, job_id)
            require(job['status'] == 'approved', 'interrupted job, inspect output before cancelling')
            job['status'] = 'running'
            save(state, record)  # Spend approval before dispatch. Never replay it.
        approved = job['scope']
        folder = Path(approved['directory'])
        try:
            resources(folder)
            with lock(state / 'state.lock'):
                require(active(load(state), job_id) == job, 'approval changed')
                data = check_input(approved)
            result = gzip.compress(data, mtime=0)
            with NamedTemporaryFile(dir=state) as staged:
                staged.write(result)
                staged.flush()
                os.fsync(staged.fileno())
                staged.seek(0)
                require(gzip.decompress(staged.read()) == data, 'output check failed')
                resources(folder)
                with lock(state / 'state.lock'):
                    require(active(load(state), job_id) == job, 'approval changed')
                    check_input(approved)
                    os.link(staged.name, folder / approved['destination'])
                    job['status'] = 'complete'
                    save(state, record)
            return record
        except Exception:
            with lock(state / 'state.lock'):
                current = load(state)
                if current['job'] == job and job['status'] == 'running':
                    job['status'] = 'failed'
                    save(state, record)
            raise


def manage(state, action, *args):
    require(os.geteuid() != 0, 'run as the owner without root privileges')
    outside_git(state.resolve())
    require(not state.is_symlink(), 'state cannot be a link')
    state.mkdir(mode=0o700, exist_ok=True)
    state = state.resolve(strict=True)
    info = state.stat()
    require(info.st_uid == os.getuid() and not info.st_mode & 0o077, 'state must be private')
    if action == 'run':
        return run(state, *args)
    with lock(state / 'state.lock'):
        record = load(state)
        access, job = record['access'], record['job']
        if action in ('list', 'status'):
            return record
        if action == 'cancel':
            active(record, args[0])['status'] = 'cancelled'
        elif action == 'approve':
            require(access == 'enabled', 'enable the module first')
            require(not job or job['status'] not in ('running', 'approved'), 'finish or cancel first')
            record['job'] = approve(state, *args)
        else:
            require(args == (MODULE['name'],), 'unsupported module')
            if action == 'add':
                require(access == 'absent', 'already installed')
                record['access'] = 'disabled'
            elif action == 'enable':
                require(access == 'disabled', 'module must be installed and disabled')
                record['access'] = 'enabled'
            else:
                require(action in ('disable', 'remove') and access != 'absent', 'unknown module')
                record['access'] = 'absent' if action == 'remove' else 'disabled'
                if job and job['status'] in ('approved', 'running'):
                    job['status'] = 'cancelled'
        save(state, record)
        return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', required=True, type=Path)
    commands = parser.add_subparsers(dest='action', required=True)
    for action in ('add', 'enable', 'disable', 'remove'):
        commands.add_parser(action).add_argument('args', nargs=1, metavar='MODULE')
    for action in ('list', 'status'):
        commands.add_parser(action)
    commands.add_parser('approve').add_argument('args', nargs=2, metavar=('SOURCE', 'OUTPUT'))
    for action in ('run', 'cancel'):
        commands.add_parser(action).add_argument('args', nargs=1, metavar='ID')
    options = parser.parse_args()
    try:
        record = manage(options.state, options.action, *getattr(options, 'args', []))
    except (OSError, HTTPException, ValueError, EOFError, KeyError, TypeError) as error:
        print(json.dumps({'error': str(error)}), file=sys.stderr)
        return 1
    print(json.dumps(record))
    return 0


if __name__ == '__main__':
    sys.exit(main())
