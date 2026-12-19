"""Bounded workstation-only file access. No shell, subprocess, model or project imports."""
from contextlib import ExitStack, contextmanager, suppress
from dataclasses import dataclass, field, replace
from fnmatch import fnmatchcase
from hashlib import sha256
import os
from pathlib import Path
import re
import secrets
import stat

MAX_FILE = 256 * 1024
MAX_FILES = 4000
MAX_SEARCH = 24 * 1024 * 1024
MAX_ENTRIES = 16000
MAX_DEPTH = 24
_TEXT = set("""txt text md markdown mdx rst tex csv tsv json jsonc yaml yml toml html htm css scss
sass less xml js mjs cjs jsx ts tsx mts cts vue svelte astro py pyi rb java go rs swift kt cs cpp
cc cxx c h hpp php sh sql lua dart glsl graphql gql""".split())
_SKIP = set("""node_modules dist build out vendor vendors __pycache__ target coverage venv
third_party third-party generated backups cache logs private uploads""".split())
_PRIVATE = re.compile(r'credentials?|secrets?|password|private[_-]?key|api[_-]?key|access[_-]?token|'
                      r'(?:^|[._-])(?:env|tokens?|keys?|private|generated|min|bundle|lock)(?:[._-]|$)', re.I)
_STOP = set('a an and as at be by can check change current do edit file files find fix for from folder '
            'has how i in is it look of on open or please project read show that the this to trace '
            'update what where why with you'.split())
_POSIX = os.name == 'posix'


def _require(ok, message='Unsafe or excluded project path.'):
    if not ok:
        raise ValueError(message)


def _allowed(name):
    return (bool(name) and name.isprintable() and not name.startswith('.') and not name.endswith((' ', '.'))
            and not any(ch in name for ch in '\\/:*?"<>|')
            and not re.match(r'^(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³]|conin\$|conout\$) *(?:\.|$)', name, re.I)
            and name.casefold() not in _SKIP and not _PRIVATE.search(name))


def _file(name):
    return (name.casefold() in ('makefile', 'dockerfile', 'readme')
            or Path(name).suffix[1:].casefold() in _TEXT)


def _link(info):
    return (stat.S_ISLNK(info.st_mode) or
            getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _stamp(s):
    return s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns


@dataclass(frozen=True)
class Snapshot:
    name: str
    text: str = field(repr=False)
    digest: str
    _stamp: tuple = field(repr=False)
    _data: bytes = field(repr=False)
    _root: tuple = field(repr=False)


@dataclass(frozen=True)
class _Save:
    name: str
    stamp: tuple
    digest: str
    backup: Path
    original_digest: str
    previous: '_Save | None' = None


@dataclass(frozen=True)
class _Directory:
    path: Path
    fd: int | None

    def at(self, name):
        return name if self.fd is not None else self.path / name

    def info(self, name):
        return os.lstat(self.at(name), dir_fd=self.fd)

    def data(self, name):
        entry = self.info(name)
        _require(stat.S_ISREG(entry.st_mode) and not _link(entry) and entry.st_nlink == 1)
        _require(name == '.gitignore' or not getattr(entry, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_HIDDEN)
        _require(entry.st_size <= MAX_FILE, 'File exceeds 256 KiB.')
        flags = os.O_RDONLY | (os.O_NOFOLLOW | os.O_NONBLOCK if _POSIX else os.O_BINARY)
        with os.fdopen(os.open(self.at(name), flags, dir_fd=self.fd), 'rb') as stream:
            opened = os.fstat(stream.fileno())
            _require(os.path.samestat(entry, opened) and stat.S_ISREG(opened.st_mode))
            data = stream.read(MAX_FILE + 1)
            _require(len(data) == entry.st_size and _stamp(self.info(name)) == _stamp(entry),
                     'File changed while reading.')
        return entry, data


@contextmanager
def _open(path, parent=None):
    info = parent.info(path.name) if parent else path.lstat()
    _require(stat.S_ISDIR(info.st_mode) and not _link(info))
    _require(not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_HIDDEN)
    if not _POSIX:
        yield _Directory(path, None)
        return
    fd = os.open(path.name if parent else path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                 dir_fd=parent.fd if parent else None)
    try:
        _require(os.path.samestat(info, os.fstat(fd)))
        yield _Directory(path, fd)
    finally:
        os.close(fd)


def _ignores(folder):
    # Conservatively retain exclusions even if a later ! rule allows a file.
    try:
        text = folder.data('.gitignore')[1].decode('utf-8-sig')
    except FileNotFoundError:
        return ()
    rules = [line.rstrip().rstrip('/').casefold() for line in text.splitlines()
             if line.strip() and not line.startswith(('#', '!'))]
    _require(len(rules) <= 1024 and all(len(rule) <= 512 for rule in rules), 'Ignore list too large.')
    return rules


def _ignored(rules, relative):
    for offset, patterns in rules:
        path = '/'.join(relative[offset:]).casefold()
        for pattern in patterns:
            value = path if '/' in pattern else relative[-1].casefold()
            pattern = pattern.lstrip('/').replace('\\', '')
            if fnmatchcase(value, pattern) or ('**/' in pattern and fnmatchcase(value, pattern.replace('**/', ''))):
                return True
    return False


def _validate(text):
    _require(not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', text),
             'Expected a UTF-8 text file without binary or terminal controls.')


def _best_line(item, terms):
    score, line = (0, 0), 1
    for i, value in enumerate(item.text.casefold().split('\n'), 1):
        matched = [word for word in terms if word in value]
        if matched:
            whole = set(re.findall(r'[\w$]+', value))
            rank = (sum(word in whole for word in matched), len(matched))
            if rank > score:
                score, line = rank, i
    return score, line


def matching_line(item, request):
    # A path in the question says which file, not which part of that file.
    query = request.casefold().replace(item.name.casefold(), ' ').replace(Path(item.name).name.casefold(), ' ')
    words = re.findall(r'[\w$]+', query)
    terms = tuple(dict.fromkeys(w for w in words if w not in _STOP))[:24]
    return _best_line(item, terms)[1]


class Workspace:
    def __init__(self, root):
        source = Path(root).absolute()
        _require(not _link(source.lstat()))
        self.root = source.resolve(strict=True)
        self.home = Path.home().resolve(strict=True)
        _require(self.root.parent != self.root and not self.home.is_relative_to(self.root),
                 'Open a project folder below your home directory or on another drive.')
        self._identity = _stamp(self.root.stat())[:2]
        self.truncated = False
        self.check_permission = None
        self._last_save = None

    @contextmanager
    def _directory(self, parts=()):
        if self.check_permission:
            self.check_permission()
        _require(self.root.resolve(strict=True) == self.root, 'Project folder changed.')
        with ExitStack() as stack:
            folder = stack.enter_context(_open(self.root))
            info = os.fstat(folder.fd) if folder.fd is not None else self.root.lstat()
            _require(_stamp(info)[:2] == self._identity, 'Project folder changed.')
            rules = [(0, _ignores(folder))]
            for depth, name in enumerate(parts[:-1], 1):
                _require(not _ignored(rules, parts[:depth]))
                folder = stack.enter_context(_open(folder.path / name, folder))
                with suppress(FileNotFoundError):
                    folder.info('.git')
                    raise ValueError('Nested repository excluded.')
                rules.append((depth, _ignores(folder)))
            if parts:
                _require(not _ignored(rules, parts))
            yield folder, rules

    @contextmanager
    def new_target(self, name):
        _require(_allowed(name) and _file(name) and len(name.encode()) <= 255,
                 'Choose a supported text filename in this folder, without a path.')
        with self._directory((name,)) as (folder, _):
            try:
                folder.info(name)
            except FileNotFoundError:
                pass
            else:
                raise ValueError(f'{name} already exists. Choose another name or request an edit.')
            _require(os.access(folder.path, os.W_OK | os.X_OK), 'Folder is not writable.')
            yield folder

    def create(self, name, text, *, approved=False):
        _require(approved is True, 'Save requires approval.')
        data = text.encode()
        _require(0 < len(data) <= MAX_FILE and b'\0' not in data, 'Expected text up to 256 KiB.')
        with self.new_target(name) as folder:
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0)
            fd = os.open(folder.at(name), flags, 0o600, dir_fd=folder.fd)
            with os.fdopen(fd, 'wb') as stream:
                opened = os.fstat(fd)
                try:
                    stream.write(data)
                    stream.flush()
                    os.fsync(fd)
                except OSError:
                    with suppress(OSError):
                        if os.path.samestat(opened, folder.info(name)):
                            os.unlink(folder.at(name), dir_fd=folder.fd)
                    raise
            info, saved = folder.data(name)
            _require(os.path.samestat(opened, info) and saved == data, 'File changed during save.')
            return self.root / name

    def files(self):
        """List bounded relative source candidates. read() rechecks every path and text."""
        return sorted(self._listing())

    def _listing(self):
        self.truncated = False
        files = {}
        left = MAX_ENTRIES

        def walk(directory, prefix, rules):
            nonlocal left
            with os.scandir(directory.fd if directory.fd is not None else directory.path) as rows:
                for entry in rows:
                    if not left or len(files) >= MAX_FILES:
                        self.truncated = True
                        return
                    left -= 1
                    parts = (*prefix, entry.name)
                    if not _allowed(entry.name) or _ignored(rules, parts):
                        continue
                    try:
                        info = directory.info(entry.name)
                        if _link(info) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_HIDDEN:
                            continue
                        if stat.S_ISDIR(info.st_mode):
                            if len(parts) >= MAX_DEPTH:
                                self.truncated = True
                                continue
                            with _open(directory.path / entry.name, directory) as child:
                                with suppress(FileNotFoundError):
                                    child.info('.git')
                                    continue
                                walk(child, parts, (*rules, (len(parts), _ignores(child))))
                        elif (stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                              and info.st_size <= MAX_FILE and _file(entry.name)):
                            files['/'.join(parts)] = info.st_size
                    except (OSError, ValueError):
                        self.truncated = True

        with self._directory() as (folder, rules):
            walk(folder, (), rules)
        return files

    def read(self, name):
        _require(isinstance(name, str))
        parts = name.split('/')
        _require(len(parts) <= MAX_DEPTH and all(map(_allowed, parts)) and _file(parts[-1]))
        with self._directory(parts) as (folder, _):
            info, data = folder.data(parts[-1])
        text = data.decode('utf-8-sig')
        _validate(text)
        return Snapshot(name, text.replace('\r\n', '\n').replace('\r', '\n'), sha256(data).hexdigest(),
                        _stamp(info), data, self._identity)

    def check(self, snapshot):
        _require(snapshot == self.read(snapshot.name), 'File changed. Review the current version again.')

    def search(self, query, limit=8):
        """Prefer exact paths and symbols, then overlap, with one matching line per file."""
        words = re.findall(r'[\w$]+', query.casefold())
        terms = tuple(dict.fromkeys(w for w in words if w not in _STOP))[:24]
        targets = {word.rstrip('.') for word in re.findall(r'[\w$./-]+', query.casefold().replace('\\', '/'))}
        files = self._listing()
        best = []
        left = MAX_SEARCH
        def order(name):
            return name.casefold() not in targets, Path(name).name.casefold() not in targets, name

        for name in sorted(files, key=order):
            if left < files[name]:
                self.truncated = True
                break
            left -= files[name]
            try:
                item = self.read(name)
            except (ValueError, OSError):
                continue
            if len(item._data) != files[name]:
                self.truncated = True
                break
            path = name.casefold()
            exact = 2 if path in targets else int(Path(path).name in targets)
            path_hits = sum(word in path for word in terms)
            score, line = _best_line(item, terms)
            if exact or path_hits or score[1]:
                best.append(((exact, score[0], score[1]+path_hits, path_hits, -len(name)), item, line))
                best.sort(key=lambda hit: hit[0], reverse=True)
                del best[max(0, min(32, limit)):]
        return [(item, line) for _, item, line in best]

    @staticmethod
    def normalized(snapshot, revised):
        """Text for diff approval, before encoding to the source format."""
        _require(isinstance(revised, str) and revised.strip(), 'Empty revision refused.')
        _validate(revised)
        source = snapshot._data
        endings = set(re.findall(rb'\r\n|\r|\n', source))
        _require(len(endings) <= 1, 'Mixed line endings. Edit manually.')
        body = revised.replace('\r\n', '\n').replace('\r', '\n')
        return body.rstrip('\n') + snapshot.text[len(snapshot.text.rstrip('\n')):]

    def apply(self, snapshot, revised, *, approved):
        _require(approved is True, 'Review and approve this change first.')
        self.check(snapshot)
        body = self.normalized(snapshot, revised)
        source = snapshot._data
        newline = b'\r\n' if b'\r\n' in source else b'\r' if b'\r' in source else b'\n'
        data = (b'\xef\xbb\xbf' if source.startswith(b'\xef\xbb\xbf') else b'') + body.encode().replace(b'\n', newline)
        _require(len(data) <= MAX_FILE and data != source, 'No change or revision too large.')
        return self._replace(snapshot, data, remember=True)

    def apply_pair(self, changes, evidence, *, approved):
        """Stage both decisions first. Restore our own first save on a failed second write."""
        _require(approved == (True, True) and all(a is True for a in approved),
                 'Approve both diffs first.')
        (first, body), (second, other) = changes
        _require(first.name != second.name and first in evidence and second in evidence)
        for item in evidence:
            self.check(item)
        original = self.apply(first, body, approved=True)
        saved = self._last_save
        try:
            _require(saved is not None, 'Could not verify the first save.')
            current, _ = self.undo_preview()
            for item in evidence:
                self.check(current if item == first else item)
            other_backup = self.apply(second, other, approved=True)
        except (OSError, ValueError, KeyboardInterrupt) as exc:
            try:
                _require(saved is not None and self._last_save == saved)
                self.undo(self.undo_preview(), approved=True)
            except (OSError, ValueError):
                raise ValueError(f'Pair interrupted. Inspect both files. First backup: {original}') from exc
            raise ValueError('Second save failed. Restored the first file.') from exc
        if self._last_save is not None:
            self._last_save = replace(self._last_save, previous=saved)
        return original, other_backup

    def undo_preview(self):
        """Return the current file and verified original bytes for local review."""
        save = self._last_save
        if save is None:
            return None
        current = self.read(save.name)
        _require(current._stamp == save.stamp and current.digest == save.digest,
                 'File changed after saving. Undo stopped to protect your changes.')
        try:
            directory = self._backup_directory(create=False)
            _require(directory == save.backup.parent)
            with _open(directory) as folder:
                info, data = folder.data(save.backup.name)
                if _POSIX:
                    _require(info.st_uid == os.getuid() and not info.st_mode & 0o077)
            _require(sha256(data).hexdigest() == save.original_digest)
        except (OSError, ValueError):
            raise ValueError('Cannot verify the original backup. Nothing changed.') from None
        return current, data

    def undo(self, reviewed, *, approved):
        _require(approved is True, 'Review and approve the undo first.')
        pair = self.undo_preview()
        _require(pair is not None and pair == reviewed, 'Review this change again.')
        previous = self._last_save.previous
        backup = self._replace(*pair, remember=False)
        self._last_save = previous
        return backup

    def _replace(self, snapshot, data, *, remember):
        self.check(snapshot)
        parts = snapshot.name.split('/')
        with self._directory(parts) as (folder, _):
            info = folder.info(parts[-1])
            _require(info.st_mode & stat.S_IWUSR and not info.st_mode & 0o7000, 'Read-only or special file.')
            if _POSIX:
                _require(info.st_uid == os.getuid(), 'Only edit files you own.')
            backup = self._backup(snapshot._data)
            temp = '.ga1a-' + secrets.token_hex(12)
            flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | (0 if _POSIX else os.O_BINARY)
            self.check(snapshot)
            fd = os.open(folder.at(temp), flags, 0o600, dir_fd=folder.fd)
            try:
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(data)
                    stream.flush()
                    if _POSIX:
                        os.fchmod(fd, stat.S_IMODE(info.st_mode))
                    os.fsync(fd)
                    stamp = os.fstat(fd)
                self.check(snapshot)
                _require(os.path.samestat(stamp, folder.info(temp)))
                _require(_stamp(folder.info(parts[-1])) == snapshot._stamp, 'File changed before saving.')
                os.replace(folder.at(temp), folder.at(parts[-1]), src_dir_fd=folder.fd, dst_dir_fd=folder.fd)
                self._last_save = None
                if remember:
                    # Rename can change ctime. Only track the file we installed.
                    with suppress(OSError):
                        installed = folder.info(parts[-1])
                        if os.path.samestat(stamp, installed):
                            self._last_save = _Save(snapshot.name, _stamp(installed), sha256(data).hexdigest(),
                                                    backup, snapshot.digest)
            finally:
                with suppress(FileNotFoundError):
                    if _POSIX or folder.path.resolve() == folder.path:
                        os.unlink(folder.at(temp), dir_fd=folder.fd)
        return backup

    def _backup_directory(self, *, create):
        directory = self.home / '.local/state/ga1a-project/backups'
        _require(not directory.is_relative_to(self.root), 'Backup must stay outside this project.')
        current = self.home
        for part in directory.relative_to(current).parts:
            current /= part
            if create:
                current.mkdir(mode=0o700, exist_ok=True)
            info = current.lstat()
            _require(not _link(info) and stat.S_ISDIR(info.st_mode), 'Unsafe backup location.')
            if _POSIX:
                _require(info.st_uid == os.getuid() and (current != directory or not info.st_mode & 0o077),
                         'Check backup directory permissions.')
        return directory

    def _backup(self, data):
        path = self._backup_directory(create=True) / (secrets.token_hex(16) + '.bak')
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | (0 if _POSIX else os.O_BINARY)
        with os.fdopen(os.open(path, flags, 0o600), 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        return path
