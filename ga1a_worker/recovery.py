"""Supervised one-file edits with a durable intent and an independent result.

State belongs to a trusted, owner-only job directory. A proposal or a recovery
decision never authorizes a write. Model output can only be candidate text.
"""
from contextlib import contextmanager
import ctypes
import difflib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import tempfile

from . import contracts

MAX_FILE = 1024 * 1024
MAX_TOTAL = 16 * MAX_FILE
_DIRECTORY = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY
_JOURNAL = "recovery.json"


def _require(ok, message="Invalid recovery data"):
    if not ok:
        raise ValueError(message)


def _hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _unique(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs))
    return result


def _absolute(path):
    path = Path(path).absolute()
    _require(".." not in path.parts and path.anchor == "/")
    # macOS gives temporary paths under these system aliases.
    if sys.platform == "darwin" and str(path).startswith(("/var/", "/tmp/")):
        path = Path("/private", *path.parts[1:])
    return path


@contextmanager
def _directory(path):
    fd = os.open("/", _DIRECTORY)
    try:
        for part in path.parts[1:]:
            child = os.open(part, _DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _identity(fd):
    s = os.fstat(fd)
    return [s.st_dev, s.st_ino]


def _read(fd, name, limit=MAX_FILE):
    f = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    with os.fdopen(f, "rb") as stream:
        s = os.fstat(f)
        _require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == os.getuid()
                 and not s.st_mode & 0o7000 and s.st_size <= limit, "Unsafe or oversized file")
        data = stream.read(limit + 1)
        end = os.stat(name, dir_fd=fd, follow_symlinks=False)
        _require(len(data) == s.st_size and b"\0" not in data and os.path.samestat(s, end)
                 and s.st_ctime_ns == end.st_ctime_ns and s.st_mtime_ns == end.st_mtime_ns
                 and s.st_size == end.st_size and s.st_mode == end.st_mode and end.st_nlink == 1,
                 "File changed or binary data")
        text = data.decode("utf-8")
        return text, [_hash(text), s.st_ino, stat.S_IMODE(s.st_mode), s.st_mtime_ns]


def _create(fd, text, mode=0o600):
    name = "image-" + secrets.token_hex(16)
    f = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
    with os.fdopen(f, "wb") as stream:
        stream.write(text.encode("utf-8"))
        stream.flush()
        os.fchmod(f, mode)
        os.fsync(f)
    return name


def _save(fd, record):
    data = _json(dict(record=record, checksum=_hash(_json(record))))
    _require(len(data.encode()) <= 16 * MAX_FILE, "Recovery record too large")
    name = _create(fd, data)
    os.replace(name, _JOURNAL, src_dir_fd=fd, dst_dir_fd=fd)
    os.fsync(fd)


def _exchange(state, image, parent, filename):
    # Both platforms use flag 2 for an atomic two-way rename. Do not emulate
    # this with os.replace, which could unlink another writer's last edit.
    symbol = {"darwin": "renameatx_np", "linux": "renameat2"}.get(sys.platform)
    fn = getattr(ctypes.CDLL(None, use_errno=True), symbol, None) if symbol else None
    if fn is None:
        raise OSError("Atomic exchange unavailable")
    fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    if fn(state, os.fsencode(image), parent, os.fsencode(filename), 2):
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))
    os.fsync(parent)
    os.fsync(state)


def _syntax(text):
    # Compile only, with no imports from the checkout and bounded parser resources.
    script = ("import resource,sys\n"
              "resource.setrlimit(resource.RLIMIT_CPU, (2, 2))\n"
              "compile(sys.stdin.buffer.read().decode('utf8'), '<candidate>', 'exec')")
    with tempfile.TemporaryDirectory() as cwd:
        try:
            result = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", script],
                                    input=text.encode("utf-8"), stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, cwd=cwd, env={}, timeout=5)
        except subprocess.TimeoutExpired:
            return False
    return result.returncode == 0


def _validate(checks, paths, schemas=None):
    _require(isinstance(checks, list) and 0 < len(checks) <= 256)
    seen = set()
    for rule in checks:
        _require(isinstance(rule, dict) and set(rule) >= {"id", "path"} and len(rule) == 3)
        key = rule["id"]
        _require(isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key)
                 and key not in seen and rule["path"] in paths, "Invalid check")
        seen.add(key)
        kind, = rule.keys() - {"id", "path"}
        value = rule[kind]
        if kind == "python_syntax":
            _require(value is True)
        elif kind == "schema_id":
            _require(isinstance(value, str) and schemas and value in schemas, "Unknown JSON schema")
        elif kind == "json":
            _require(json.loads(_json(value)) == value)
        else:
            _require(isinstance(value, str) and (kind == "exact" or (kind == "contains" and value)
                     or (kind == "sha256" and re.fullmatch("[0-9a-f]{64}", value))))
    _require(len(_json(checks).encode()) <= 2 * MAX_FILE)


def _passes(text, rule):
    if "exact" in rule:
        return text == rule["exact"]
    if "sha256" in rule:
        return _hash(text) == rule["sha256"]
    if "contains" in rule:
        return rule["contains"] in text
    if "python_syntax" in rule:
        return _syntax(text)
    try:
        return _json(json.loads(text, object_pairs_hook=_unique)) == _json(rule["json"])
    except (ValueError, RecursionError):
        return False


def _snapshot(marks):
    return {path: mark[0] for path, mark in marks.items()}


class Workspace:
    """Bind one serialized journal to an isolated root and explicit file set."""

    def __init__(self, root, state_dir, paths, *, schemas=None, verification=None):
        self.root, self.state = _absolute(root), _absolute(state_dir)
        _require(self.root != self.state and self.root not in self.state.parents
                 and self.state not in self.root.parents, "State must be outside the workspace")
        _require(all(not os.path.lexists(d / ".git") for d in (self.state, *self.state.parents)),
                 "Keep job records outside checkouts")
        _require(isinstance(paths, (tuple, list, set)) and 0 < len(paths) <= 1024)
        for name in paths:
            _require(isinstance(name, str) and name and "\\" not in name and ":" not in name
                     and all(part and not part.startswith(".") and part.strip() == part
                             for part in name.split("/"))
                     and not any(ord(c) < 32 for c in name), "Invalid workspace path")
        self.paths = tuple(sorted(paths))
        _require(len(set(p.casefold() for p in paths)) == len(paths), "Duplicate workspace path")
        _require(all(part.casefold() != ".git" for part in (*self.root.parts, *self.state.parts)))
        with _directory(self.root) as fd:
            self.root_id = _identity(fd)
        # Also compare inode identity for case-insensitive filesystem aliases.
        _require(not any(d.samefile(self.root) for d in self.state.parents),
                 "Keep job records outside the workspace")
        with _directory(self.state.parent) as parent:
            try:
                os.mkdir(self.state.name, 0o700, dir_fd=parent)
                os.fsync(parent)
            except FileExistsError:
                pass
        with _directory(self.state) as fd:
            self.state_id = _identity(fd)
        _require(self.state_id[0] == self.root_id[0] and self.state_id != self.root_id,
                 "A separate same-volume journal is required")
        _require(not any(d.samefile(self.state) for d in self.root.parents))
        # Pin the submitted contracts to every approval without changing legacy scopes.
        scope = [str(self.root), self.root_id, self.state_id, self.paths]
        self._schemas = json.loads(_json(schemas or {}))
        if self._schemas:
            scope.append(self._schemas)
        if verification:
            scope.append(["verification", verification])
        self.scope = _hash(_json(scope))
        with self._locked() as (fd, record):
            if record is None:
                _, marks = self._scan()
                _save(fd, dict(scope=self.scope, phase="idle", before=marks,
                               last_verified=None, digest=None, failed=[]))

    @contextmanager
    def _locked(self):
        with _directory(self.state) as fd:
            st = os.fstat(fd)
            _require(st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700
                     and _identity(fd) == self.state_id, "Expected a private journal directory")
            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                raw, mark = _read(fd, _JOURNAL, 16 * MAX_FILE)
            except FileNotFoundError:
                _require(not os.listdir(fd), "Missing recovery journal")
                yield fd, None
                return
            data = json.loads(raw, object_pairs_hook=_unique)
            record = data["record"]
            _require(mark[2] == 0o600 and data["checksum"] == _hash(_json(record))
                     and record["scope"] == self.scope, "Invalid journal or changed workspace")
            yield fd, record

    def _scan(self):
        texts, marks = {}, {}
        total = 0
        with _directory(self.root) as root:
            _require(_identity(root) == self.root_id, "Changed workspace")
        for name in self.paths:
            path = self.root / name
            with _directory(path.parent) as parent:
                _require(os.fstat(parent).st_dev == self.root_id[0])
                text, mark = _read(parent, path.name)
                total += len(text.encode())
                _require(total <= MAX_TOTAL, "Narrow the approved working set")
                texts[name], marks[name] = text, mark
        _require(len({m[1] for m in marks.values()}) == len(marks), "File alias")
        return texts, marks

    def capture(self):
        texts, marks = self._scan()
        return texts, _snapshot(marks)

    def read(self):
        return self.capture()[0]

    def snapshot(self):
        return self.capture()[1]

    def failures(self, texts, checks):
        def passes(rule):
            text = texts[rule["path"]]
            if "schema_id" in rule:
                return not contracts.review(text, rule, self._schemas, _unique)
            return _passes(text, rule)

        return [c["id"] for c in checks if not passes(c)]

    def check(self, checks):
        _validate(checks, self.paths, self._schemas)
        texts, before = self._scan()
        failed = self.failures(texts, checks)
        _require(self._scan()[1] == before, "File changed during verification")
        return failed

    def propose(self, path, text, *, expected, checks):
        """Save the entire approved input identity and candidate before any edit."""
        _validate(checks, self.paths, self._schemas)
        _require(any(c["path"] == path for c in checks), "Missing target check")
        _require(isinstance(text, str) and "\0" not in text and len(text.encode()) <= MAX_FILE)
        with self._locked() as (fd, record):
            status = self._recover(fd, record)
            _require(status["phase"] in ("idle", "verified", "rolled_back"), "Pending change or conflict")
            texts, before = self._scan()
            _require(before == self._current(record) and expected == _snapshot(before), "Stale input")
            _require(text != texts[path], "Unchanged proposal")
            _require(before[path][2] & 0o200 and not before[path][2] & 0o022, "Unsafe write permissions")
            _require(sum(len(v.encode()) for k, v in texts.items() if k != path)
                     + len(text.encode()) <= MAX_TOTAL)
            proposal = dict(scope=self.scope, phase="proposed", before=before,
                            last_verified=record["last_verified"], path=path, checks=checks,
                            old=texts[path], text=text, nonce=secrets.token_hex(16), failed=[])
            proposal["digest"] = _hash(_json(proposal))
            _save(fd, proposal)
            return proposal["digest"]

    def candidate(self, digest, path):
        """Read the exact journalled replacement to recheck a pending edit."""
        with self._locked() as (_, r):
            _require(digest and digest == r["digest"] and path == r["path"])
            return r["text"]

    def diff(self):
        with self._locked() as (_, r):
            if not r or not r.get("path"):
                return ""
            return "".join(difflib.unified_diff(r["old"].splitlines(True), r["text"].splitlines(True),
                                                fromfile=r["path"], tofile=r["path"]))

    @staticmethod
    def _current(r):
        return r["after"] if r["phase"] in ("applied", "verified", "failed") else r["before"]

    @staticmethod
    def _status(r, phase=None):
        return dict(phase=phase or r["phase"], digest=r["digest"], failed=r["failed"],
                    last_verified=r["last_verified"])

    def _recover(self, fd, r):
        """Observe both ends of the exchange. Never repeat it on restart."""
        _require(r is not None)
        marks = self._scan()[1]
        phase = r["phase"]
        if phase in ("applying", "reverting"):
            image = _read(fd, r["image"])[1]
            if marks == r["after"] and image == r["before"][r["path"]]:
                r["phase"] = "applied" if phase == "applying" else r["from_phase"]
            elif marks == r["before"] and image == r["after"][r["path"]]:
                r["phase"] = "rolled_back" if phase == "reverting" else "proposed"
            else:
                return self._status(r, "conflict")
            _save(fd, r)
        if marks != self._current(r):
            return self._status(r, "conflict")
        if r.get("image") and r["phase"] in ("verified", "rolled_back", "proposed"):
            # Only the active transaction needs a rollback inode. Never delete
            # a changed backup, including writes via an old open descriptor.
            wanted = r["before" if r["phase"] == "verified" else "after"][r["path"]]
            try:
                image = _read(fd, r["image"])[1]
            except FileNotFoundError:
                pass  # an interruption between unlink and saving the journal
            else:
                if image != wanted:
                    return self._status(r, "conflict")
                os.unlink(r["image"], dir_fd=fd)
            del r["image"]
            _save(fd, r)
        return self._status(r)

    def reconcile(self):
        with self._locked() as (fd, r):
            return self._recover(fd, r)

    def _swap(self, fd, r, before, after):
        name = r["path"]
        path = self.root / name
        with _directory(path.parent) as parent:
            _require(_read(fd, r["image"])[1] == after[name] and self._scan()[1] == before
                     and _read(parent, path.name)[1] == before[name], "Input changed before exchange")
            _exchange(fd, r["image"], parent, path.name)
            # A late writer can race our last observation. Restore its entry
            # if our candidate is still present. Otherwise retain both images.
            try:
                unchanged = _read(fd, r["image"])[1] == before[name]
            except (OSError, ValueError):
                unchanged = False
            if not unchanged and _read(parent, path.name)[1] == after[name]:
                _exchange(fd, r["image"], parent, path.name)
                return self._status(r, "conflict")
        return self._recover(fd, r)

    def apply(self, digest):
        with self._locked() as (fd, r):
            status = self._recover(fd, r)
            _require(digest and digest == r["digest"], "Approval does not match")
            if status["phase"] != "proposed":
                return status
            image = _create(fd, r["text"], r["before"][r["path"]][2])
            after = dict(r["before"])
            after[r["path"]] = _read(fd, image)[1]
            r.update(phase="applying", image=image, after=after)
            _save(fd, r)
            return self._swap(fd, r, r["before"], after)

    def verify(self):
        with self._locked() as (fd, r):
            status = self._recover(fd, r)
            if status["phase"] != "applied":
                return status
            failed = self.check(r["checks"])
            if self._scan()[1] != r["after"] or _read(fd, r["image"])[1] != r["before"][r["path"]]:
                return self._status(r, "conflict")
            r.update(phase="failed" if failed else "verified", failed=failed)
            if not failed:
                r["last_verified"] = dict(digest=r["digest"], snapshot=_snapshot(r["after"]))
            _save(fd, r)
            return self._recover(fd, r)

    def rollback(self, digest):
        with self._locked() as (fd, r):
            status = self._recover(fd, r)
            _require(digest and digest == r["digest"], "Approval does not match")
            if r["phase"] == "proposed":
                r.update(phase="rolled_back")
                _save(fd, r)
                return self._recover(fd, r)
            if status["phase"] not in ("failed", "applied"):
                return status
            r.update(from_phase=r["phase"], phase="reverting")
            _save(fd, r)
            return self._swap(fd, r, r["after"], r["before"])
