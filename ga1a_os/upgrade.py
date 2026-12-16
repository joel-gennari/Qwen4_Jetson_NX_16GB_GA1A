"""Install a signed stable release or roll back to a verified local version."""
import argparse
from contextlib import contextmanager, nullcontext
import fcntl
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import zipfile
import zlib

from ga1a_os import package, release, updates
from ga1a_os.package import require


def local_archive(archive, digest):
    require(archive.is_absolute() and archive.resolve() == archive and archive.is_file(),
            'Use the absolute path to a regular archive without links')
    require(re.fullmatch('[0-9a-f]{64}', digest), 'Expected a lowercase SHA-256 digest')
    with archive.open('rb') as source:
        data = source.read(release.MAX_ARCHIVE + 1)
    require(len(data) <= release.MAX_ARCHIVE and sha256(data).hexdigest() == digest, 'Installer SHA-256 mismatch')
    return data


def check_engine(active, files):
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


@contextmanager
def idle_gateway():
    # The reference gateway holds this lock for its entire lifetime, including startup.
    state = Path.home() / '.local/state/ga1a'
    require(state.resolve() == state, 'Linked gateway state')
    package.private(state)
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
        yield
    finally:
        os.close(fd)


def switch(info, *, installed):
    require(os.getuid() == os.geteuid() != 0, 'Run as the installed owner without sudo')
    root = Path.home() / '.local/share' / ('ga1a-os' if installed else 'ga1a-local')
    require(root.resolve() == root, 'Linked installation directory')
    current = root / 'current'
    selected = os.readlink(current) if os.path.lexists(current) else None
    before = None
    if selected:
        before = selected.split('/')[-1]
        updates.numbers(before)
        require(selected == 'releases/' + before, 'Unknown current link')
    if installed:
        require(selected and Path(__file__).resolve().parents[1] == root / selected,
                'Run the installed Jetson command')
    elif before:
        require((root / selected / 'ga1a_os/local.py').is_file(), 'Unknown local installation')

    signed = None
    if info.install:
        signed = release.fetch(before)
        if signed and not installed and not before:
            require(updates.numbers(signed[0]) >= updates.numbers(updates.current()),
                    'Published version predates this source. Use a stable source release')
        if signed is None:
            print(f'GA1A {before} is already current or newer.')
            return
    elif info.to is not None:
        require(before, 'No installed version to roll back')
        signed = release.cached(root, info.to)
    if signed:
        expected, data, signature = signed
    else:
        data = local_archive(info.archive, info.sha256)

    # Recheck selection under the package lock. Never run the zipapp entry point.
    def check_change(active, target, files):
        require(active == selected, 'Selected version changed. Relaunch GA1A')
        after = updates.numbers(target)
        if before:
            previous = updates.numbers(before)
            require((info.action == 'update' and after > previous)
                    or (info.action == 'rollback' and after < previous),
                    'Use update for a newer release or rollback for an older installed release')
        if signed:
            require(target == expected, 'Release tag and package version differ')
            require(files.get('ga1a_os/release.pub') == release.PUBLIC.read_bytes(),
                    'Signing key change requires manual review')
            require({'ga1a_os/upgrade.py', 'ga1a_os/release.py', 'ga1a_os/updates.py',
                     'ga1a_os/package.py', 'ga1a_os/local.py', 'ga1a'}.issubset(files),
                    'Missing update tools')
        if installed:
            check_engine(root / active, files)

    def remember():
        if info.install:
            release.retain(root, expected, data, signature)

    with idle_gateway() if installed else nullcontext():
        version = package.manage(BytesIO(data), 'install' if info.action == 'update' else 'rollback',
                                 root, check_change=check_change, before_switch=remember)
    print(f'GA1A {version} selected. No services started.')
    if not installed:
        print('Launch with sh ~/.local/share/ga1a-local/current/ga1a')


def main(args, *, installed):
    cli = argparse.ArgumentParser(prog='ga1a', description=__doc__, allow_abbrev=False)
    cli.add_argument('action', choices=('update', 'rollback'))
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument('--install', action='store_true', help='download and install the latest signed release')
    source.add_argument('--to', metavar='VERSION', help='roll back to a cached signed release')
    if installed:
        source.add_argument('--archive', type=Path, help='absolute path to a trusted local zipapp')
        cli.add_argument('--sha256', help='trusted SHA-256 of the entire local archive')
    info = cli.parse_args(args)
    if info.install and info.action != 'update' or info.to is not None and info.action != 'rollback':
        cli.error('Use update --install or rollback --to VERSION')
    if installed and (info.archive is None) != (info.sha256 is None):
        cli.error('Supply --archive and --sha256 together')
    try:
        switch(info, installed=installed)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError,
            zipfile.BadZipFile, zlib.error) as exc:
        print(f'GA1A {info.action} failed. {exc}', file=sys.stderr)
        return 1
    return 0
