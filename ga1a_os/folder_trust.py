"""Workstation-only folder consent. A checkout cannot grant itself access."""
from hashlib import sha256
import os
from pathlib import Path
import stat

from ga1a_os.project import blue, clean
from ga1a_os.workspace import Workspace, _link


def display_path(root):
    return clean(str(root)).replace('\n', r'\n').replace('\t', r'\t')


def protected(root, home):
    if root == home:
        return 'Your home folder is protected.'
    if root == root.parent or home.is_relative_to(root):
        return 'This top-level folder is protected.'
    if root.parent == home and root.name.casefold() in {'desktop', 'documents', 'downloads'}:
        return f'The top level of {root.name} is protected.'
    if any(part.startswith('.') for part in root.parts):
        return 'Hidden folders are protected.'
    return ''


class Grant:
    """One local, private marker per canonical directory and filesystem identity."""
    def __init__(self, workspace):
        self.home = workspace.home
        self.root = workspace.root
        info = self.root.stat()
        self.identity = (info.st_dev, info.st_ino, getattr(info, 'st_birthtime', None))
        key = os.fsencode(self.root) + b'\0' + repr(self.identity).encode()
        self.key = sha256(key).hexdigest()

    def marker(self, create=False, *, group='trust'):
        if group not in ('trust', 'notes', 'manual'):
            raise ValueError('Invalid project storage group.')
        directory = self.home
        for name in ('.local', 'state', 'ga1a-project', group):
            directory /= name
            if create:
                directory.mkdir(mode=0o700, exist_ok=True)
            info = directory.lstat()
            if _link(info) or not stat.S_ISDIR(info.st_mode):
                raise ValueError('Invalid trust directory.')
            if os.name == 'posix' and (info.st_uid != os.getuid() or info.st_mode & 0o022
                                       or (name == group and info.st_mode & 0o077)):
                raise ValueError('Check trust directory permissions.')
        return directory / self.key

    def current(self):
        try:
            info = self.root.lstat()
            return (not _link(info) and stat.S_ISDIR(info.st_mode)
                    and (info.st_dev, info.st_ino, getattr(info, 'st_birthtime', None)) == self.identity
                    and self.root.resolve(strict=True) == self.root)
        except (OSError, RuntimeError):
            return False

    def has_marker(self, group="trust"):
        try:
            info = self.marker(group=group).lstat()
        except FileNotFoundError:
            return False
        if (_link(info) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size
                or (os.name == 'posix' and (info.st_uid != os.getuid() or info.st_mode & 0o077))):
            raise ValueError('Invalid folder trust record.')
        return True

    def saved(self):
        return self.has_marker() and self.current()

    def remember(self):
        if not self.current() or not self.identity[1]:
            raise ValueError('Cannot verify folder identity.')
        path = self.marker(create=True)
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))

    def automatic(self):
        return not self.has_marker('manual')

    def set_automatic(self, enabled):
        if not self.saved():
            raise ValueError('Folder trust ended.')
        if enabled == self.automatic():
            return
        path = self.marker(create=True, group='manual')
        if enabled:
            path.unlink()
        else:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))

    def forget(self):
        if self.has_marker():
            self.marker().unlink(missing_ok=True)


def choose(root, *, chat_only=False):
    """Return workspace, remembered consent and a chat-only explanation."""
    if chat_only:
        return None, None, 'You started GA1A with chat only.'
    root = Path(root).resolve(strict=True)
    reason = protected(root, Path.home().resolve())
    if reason:
        return None, None, reason
    ws = Workspace(root)
    grant = Grant(ws)
    try:
        if grant.saved():
            grant.automatic()  # Verify the saved write preference before opening.
            return ws, grant, ''
    except (OSError, ValueError):
        return None, None, 'Cannot verify saved trust. Check the local trust directory.'
    print(blue('\n  Allow GA1A to work in this folder?'))
    print('  '+display_path(root))
    print('  Search locally. Use /write to toggle automatic saves.\n')
    print('  1  Trust this folder · Auto-share with Jetson and save changes automatically')
    print('  2  Allow for this session · Ask before sharing and saving')
    print('  3  Chat only  (default)')
    while True:
        choice = input(blue('  Choose 1, 2 or 3 [3]  ')).strip()
        if choice in ('', '3'):
            return None, None, 'You chose chat only for this session.'
        if choice in ('1', '2'):
            if not grant.current():
                return None, None, 'Folder changed. Restart GA1A to review it.'
            if choice == '2':
                return ws, None, ''
            try:
                grant.remember()
            except (OSError, ValueError):
                return None, None, 'Could not save folder trust. File access stays off.'
            return ws, grant, ''
