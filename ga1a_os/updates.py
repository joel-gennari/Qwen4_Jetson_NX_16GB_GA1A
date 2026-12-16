"""Optional GitHub Release notices. Only a validated numeric version crosses into chat."""
from contextlib import closing
import fcntl
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
import stat
import threading
import time

REPOSITORY_ID = 1493568460
REPOSITORY = f'/repositories/{REPOSITORY_ID}'
LIMIT = 256 * 1024
DAY = 86400
ERRORS = (OSError, HTTPException, ValueError, RecursionError, RuntimeError)
HELP = '/update   Check GitHub once     /update on|off   Daily checks     /changelog'


def numbers(version):
    part = r'(?:0|[1-9][0-9]{0,8})'
    if not isinstance(version, str) or not re.fullmatch(rf'{part}\.{part}\.{part}', version):
        raise ValueError('Expected a stable GA1A version')
    return tuple(map(int, version.split('.')))


def current():
    root = Path(__file__).resolve().parents[1]
    if root.parent.name == 'releases' and (root / 'ga1a_os/runtime.sha256').is_file():
        version = root.name
    else:
        # The source ZIP has no Git metadata. Use the fresh installer's version without running it.
        match = re.search(r"^VERSION = '([^']+)'$", (root / 'install-ga1a').read_text(), re.M)
        if not match:
            raise ValueError('Missing version')
        version = match[1]
    numbers(version)
    return version


def github(path):
    with closing(HTTPSConnection('api.github.com', timeout=3)) as client:
        client.request('GET', path,
                       headers={'User-Agent': 'GA1A', 'Accept': 'application/vnd.github+json'})
        with client.getresponse() as response:
            if response.status == 404:
                return None
            if response.status != 200:
                raise ValueError('Release lookup failed')
            data = response.read(LIMIT + 1)
            if len(data) > LIMIT:
                raise ValueError('Oversized release')
    return json.loads(data)


def changelog():
    # Resolve the public name at request time so repository renames do not break links.
    row = github(REPOSITORY)
    if (not isinstance(row, dict) or row.get('id') != REPOSITORY_ID
            or not isinstance(row.get('full_name'), str)
            or not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_-]+', row['full_name'])):
        raise ValueError('Invalid GitHub repository')
    return f"https://github.com/{row['full_name']}/releases"


def latest():
    return stable_version(github(REPOSITORY + '/releases/latest'))


def stable_version(row):
    if row is None:
        return None
    if (not isinstance(row, dict) or row.get('draft') is not False
            or row.get('prerelease') is not False or not isinstance(row.get('tag_name'), str)):
        raise ValueError('Invalid release')
    version = row['tag_name'].removeprefix('v')
    numbers(version)
    return version


def report(version, *, quiet=False):
    installed = current()
    if version and numbers(version) > numbers(installed):
        return (f'GA1A {version} is available. You have {installed}. See /changelog.'
                '\n  Exit chat and run your launcher with update --install.')
    if quiet:
        return ''
    if not version:
        return f'GA1A {installed}. No public stable release found.'
    return f'GA1A {installed}. Latest stable release {version}. No upgrade needed.'


def preference():
    directory = Path.home() / '.config/ga1a'
    if directory.resolve() != directory or any((p / '.git').exists() for p in (directory, *directory.parents)):
        raise ValueError('Use a private configuration outside Git')
    for folder in (directory.parent, directory):
        if folder.exists():
            info = folder.stat()
            if info.st_uid != os.getuid() or info.st_mode & 0o022:
                raise ValueError('Unsafe configuration directory')
    return directory / 'updates'


def setting(enabled):
    path = preference()
    if enabled:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not os.path.lexists(path):
            with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w') as out:
                out.write('daily 0 -')
    if os.path.lexists(path):
        with open_setting(path) as stream:
            read_setting(stream)
            if not enabled:
                path.unlink()


def open_setting(path):
    fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK)
    info = os.fstat(fd)
    if info.st_uid != os.getuid() or info.st_mode != stat.S_IFREG | 0o600 or info.st_nlink != 1:
        os.close(fd)
        raise ValueError('Invalid update preference')
    return os.fdopen(fd, 'r+', encoding='ascii')


def read_setting(stream):
    fields = stream.read(100).split()
    if len(fields) != 3 or fields[0] != 'daily' or not fields[1].isdecimal() or stream.read(1):
        raise ValueError('Invalid update preference')
    version = None if fields[2] == '-' else fields[2]
    if version:
        numbers(version)
    return int(fields[1]), version


def daily():
    # Lock only to reserve today's request. Disabling unlinks this file, so even an
    # in-flight check cannot recreate the preference or turn checks back on.
    path = preference()
    with open_setting(path) as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        checked, cached = read_setting(stream)
        now = int(time.time())
        if 0 <= now - checked < DAY:
            return cached

        def save(version):
            stream.seek(0)
            stream.write(f'daily {now} {version or "-"}')
            stream.truncate()
            stream.flush()

        save(None)
        fcntl.flock(stream, fcntl.LOCK_UN)
        version = latest()
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not os.path.samestat(path.lstat(), os.fstat(stream.fileno())):
            return None
        save(version)
        return version


class Notices:
    """Print only between turns. A slow or offline check never holds up the prompt."""
    def __init__(self):
        self.message = ''
        self.dismissed = False
        print('  ' + HELP)
        try:
            path = preference()
            if not path.is_file():
                return
            with open_setting(path) as stream:
                checked, cached = read_setting(stream)
            if 0 <= time.time() - checked < DAY:
                self.message = report(cached, quiet=True)
            else:
                threading.Thread(target=self.check, daemon=True).start()
        except ERRORS:
            pass

    def check(self):
        try:
            self.message = report(daily(), quiet=True)
        except ERRORS:
            pass

    def show(self):
        if self.message and not self.dismissed:
            print('  ' + self.message)
            self.dismissed = True

    def handle(self, command):
        if command not in ('/update', '/update on', '/update off', '/changelog'):
            return False
        self.dismissed = True
        command_line(command[1:].split())
        return True


def command_line(args, *, installed=False):
    if args[:1] == ['rollback'] or (args[:1] == ['update'] and any(arg.startswith('--') for arg in args)):
        from ga1a_os.upgrade import main
        return main(args, installed=installed)
    try:
        if args == ['update']:
            print('  ' + report(latest()))
        elif args == ['changelog']:
            print('  ' + changelog())
        elif args in (['update', 'on'], ['update', 'off']):
            setting(args[-1] == 'on')
            print(f'  Daily GitHub release checks {args[-1]}.')
        else:
            print('  ' + HELP)
            if installed:
                print('  ga1a update|rollback --archive /absolute/path/package.pyz --sha256 DIGEST')
            return 2
    except ERRORS:
        if args in (['update'], ['changelog']):
            print('  Could not reach a valid GitHub release page. Try again later.')
        else:
            print('  Could not change daily checks. Inspect ~/.config/ga1a/updates.')
        return 1
    return 0
