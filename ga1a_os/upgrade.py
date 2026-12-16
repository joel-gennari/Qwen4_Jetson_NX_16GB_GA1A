"""Switch installed Jetson owner tools using a local archive and an independently trusted digest."""
import argparse
import fcntl
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
import stat
import sys
import zipfile
import zlib

from ga1a_os import package, updates
from ga1a_os.package import require


def switch(action, archive, digest):
    require(os.getuid() == os.geteuid() != 0, 'Run as the installed owner without sudo')
    home = Path.home()
    root = home / '.local/share/ga1a-os'
    state = home / '.local/state/ga1a'
    active = Path(__file__).resolve().parents[1]
    require(active.parent == root / 'releases' and state.resolve() == state,
            'Run the installed Jetson command')
    package.private(state)
    require(archive.is_absolute() and archive.resolve() == archive and archive.is_file(),
            'Use the absolute path to a regular archive without links')
    require(re.fullmatch('[0-9a-f]{64}', digest), 'Expected a lowercase SHA-256 digest')
    limit = 32 * 1024**2
    with archive.open('rb') as source:
        data = source.read(limit + 1)
    require(len(data) <= limit and sha256(data).hexdigest() == digest, 'Installer SHA-256 mismatch')

    # Use the exact bytes checked above. Never execute the archive's entry point.
    def check_change(selected, target, files):
        require(selected == 'releases/' + active.name, 'Selected version changed. Relaunch GA1A')
        before, after = updates.numbers(active.name), updates.numbers(target)
        require((action == 'update' and after > before) or (action == 'rollback' and after < before),
                'Use update for a newer release or rollback for an older installed release')
        # The owner tools can change independently of the qualified engine.
        pins = {'ga1a_os/runtime.sha256', 'ga1a_os/required.sha256'}
        required = {'ga1a_os/terminal.py', 'ga1a_os/headless.py', 'ga1a_os/__init__.py'}
        require(required.union(pins).issubset(files), 'Missing owner tools')
        engine = {str(p.relative_to(active)) for p in (active / 'engine').rglob('*') if not p.is_dir()}
        require(engine and engine == {name for name in files if name.startswith('engine/')},
                'Engine file list changed')
        for name in pins.union(engine):
            path = active / name
            require(path.resolve() == path and path.read_bytes() == files[name],
                    'Engine change requires separate qualification')

    # The reference gateway holds this lock for its entire lifetime, including startup.
    fd = os.open(state / 'lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        require(info.st_uid == os.getuid() and info.st_mode == stat.S_IFREG | 0o600 and info.st_nlink == 1,
                'Inspect the gateway lock')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Gateway busy. Wait for an idle maintenance window') from None
        require(not os.path.lexists(state / 'access.json'), 'Inspect the existing gateway session')
        return package.manage(BytesIO(data), 'install' if action == 'update' else 'rollback', root,
                              check_change=check_change)
    finally:
        os.close(fd)


def main(args):
    cli = argparse.ArgumentParser(prog='ga1a', description=__doc__, allow_abbrev=False)
    cli.add_argument('action', choices=('update', 'rollback'))
    cli.add_argument('--archive', type=Path, required=True)
    cli.add_argument('--sha256', required=True, help='trusted SHA-256 of the entire archive')
    info = cli.parse_args(args)
    try:
        version = switch(info.action, info.archive, info.sha256)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, zipfile.BadZipFile, zlib.error) as exc:
        print(f'GA1A {info.action} failed. {exc}', file=sys.stderr)
        return 1
    print(f'GA1A {version} selected. Keep both archives for recovery. No services started.')
    return 0
