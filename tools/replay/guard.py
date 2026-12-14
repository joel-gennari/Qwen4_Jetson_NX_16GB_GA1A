"""Local analysis workspace and Git pre-push check. Never print matched data."""
import base64
from contextlib import closing
import hashlib
import os
from pathlib import Path
import re
import runpy
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unicodedata

# Isolated Python omits the script directory. Load only the adjacent installed helper.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay

# In production use the reviewed, installed copy even when pushing another branch.
HERE = Path(__file__).resolve().parent
AUDIT = HERE / "release_audit.py" if HERE == replay.STORE else HERE.parent / "audit.py"
findings = runpy.run_path(str(AUDIT))["findings"]

WORK = replay.STORE / "analysis"
HOOK = b'''#!/bin/sh
# Local Qwen replay privacy check. Missing helper must reject the push.
set -eu
exec "$HOME/.local/bin/qwen-replay" pre-push
'''
LIMIT = 12 * 1024 * 1024
RESERVED = re.compile(
    r"(^|/)(?:private|replay[-_](?:analysis|exports?|reports?|workspace|private)|"
    r"private[-_]replay|replay\.key|requests\.sqlite3)(?:[./_-]|$)|"
    r"\.(?:private|key|sqlite\w*|db|log)(?:-wal|-shm|-journal)?$", re.I)


class Blocked(Exception):
    pass


def words(text):
    text = re.sub(r"\\[nrt]", " ", text)
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())


def numbers(text):
    """Keep long digit sequences comparable through changes in phone formatting."""
    for match in re.finditer(r"(?<![0-9])[0-9](?:[ ().+-]{0,3}[0-9]){8,17}(?![0-9])", text):
        yield re.sub(r"[^0-9]", "", match.group())


class Matches:
    """Keep comparisons in memory. No persistent index or diagnostic excerpts."""
    def __init__(self, key):
        self.secrets = {key, key.hex().encode(), base64.b64encode(key)}
        self.phrases = {}
        self.files = set()
        self.numbers = set()

    def remember_record(self, record):
        for field in ("thread", "task"):
            if len(record[field]) >= 12:
                self.secrets.add(record[field].encode())
        for summary in record.get("outcomes", []):
            self.remember(summary)
        for message in record["messages"]:
            for part in message["text"]:
                self.remember(part)

    def remember(self, text):
        self.numbers.update(numbers(text))
        tokens = words(text)
        if not tokens:
            return
        size = min(8, len(tokens))
        if size < 8 and len("".join(tokens)) < (10 if size == 1 else 6):
            # Very short instructions collide with ordinary code. Match whole files.
            self.files.add(hashlib.sha256(text.strip().encode()).digest())
            return
        # Also catch substantial partial quotes. Ignore common short word groups.
        if len(tokens) > 5:
            for i in range(len(tokens) - 4):
                span = tuple(tokens[i:i + 5])
                # A grouped measurement can contribute several numeric tokens.
                # Require five words here, retaining the full eight-token check.
                if all(any(c.isalpha() for c in w) for w in span) and sum(map(len, span)) >= 24:
                    self.phrases.setdefault(5, set()).add(span)
        phrases = self.phrases.setdefault(size, set())
        for i in range(len(tokens) - size + 1):
            phrases.add(tuple(tokens[i:i + size]))

    def check(self, data, name=False):
        if b"\x00" in data or len(data) > LIMIT:
            raise Blocked("binary or oversized object")
        text = data.decode("utf8")
        if name and RESERVED.search(text):
            raise Blocked("private output path")
        if hashlib.sha256(data.strip()).digest() in self.files:
            raise Blocked("private file")
        if any(secret in data for secret in self.secrets):
            raise Blocked("private identifier or key")
        # Scan all outgoing text, including messages, tags and tree names.
        # Keep warnings generic, even if an identifying detail is in a filename.
        if next(findings(text if name else "outgoing", b"" if name else data), None):
            raise Blocked("release privacy rule")
        if not self.numbers.isdisjoint(numbers(text)):
            raise Blocked("private number")
        tokens = words(text)
        for size, phrases in self.phrases.items():
            if any(tuple(tokens[i:i + size]) in phrases for i in range(len(tokens) - size + 1)):
                raise Blocked("private text overlap")


def sources(common):
    for directory in (replay.STORE, replay.KEY.parent, WORK):
        replay.private(directory, directory=True)
        replay.require(not any((path / ".git").exists() for path in (directory, *directory.parents)))
    replay.private(replay.KEY)
    replay.private(replay.DB)
    key = replay.KEY.read_bytes()
    replay.require(len(key) == 32)
    index = Matches(key)
    cipher = replay.AESGCM(replay.tag(key, "replay-v1"))
    with closing(sqlite3.connect(replay.DB.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        repo = replay.tag(key, str(common))
        replay.require(db.execute("SELECT 1 FROM projects WHERE repo=?", (repo,)).fetchone())
        for project, revision, sealed in db.execute("SELECT repo, revision, sealed FROM receipts"):
            record = replay.unpack(cipher, project + revision, sealed)
            replay.require(replay.tag(key, record["commit"]) == revision)
            index.remember_record(record)
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='examples'").fetchone():
            for project, token, sealed in db.execute("SELECT repo, token, sealed FROM examples"):
                record = replay.unpack(cipher, b"example-v1" + project + token, sealed)
                replay.require(replay.request_id(key, record) == token)
                index.remember_record(record)
    # No silent omission of unreadable files, links or nested repositories.
    pending = [WORK]
    while pending:
        for path in pending.pop().iterdir():
            info = path.lstat()
            replay.require(path.name != ".git" and info.st_uid == os.getuid())
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
            else:
                replay.require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= LIMIT)
                data = path.read_bytes()
                replay.require(b"\x00" not in data)
                index.files.add(hashlib.sha256(data.strip()).digest())
                index.remember(data.decode("utf8"))
    return index


def revisions(lines, index):
    tips, bases = set(), set()
    width = {"sha1": 40, "sha256": 64}[replay.git("rev-parse", "--show-object-format")]
    zero = "0" * width
    for line in lines:
        _, new, destination, old = line.split()
        for oid in (new, old):
            replay.require(len(oid) == width and re.fullmatch("[a-f0-9]+", oid))
        if new == zero:
            continue
        index.check(destination.encode(), name=True)
        tips.add(new)
        if old != zero:
            bases.add(old)
    if not tips:
        return [], width
    replay.require(replay.git("rev-parse", "--is-shallow-repository") == "false")
    ids = replay.git("rev-list", "--objects", "--no-object-names", *tips,
                     *("^" + oid for oid in bases))
    return ids.splitlines(), width


def inspect_tree(data, width, index):
    # Tree entries are mode, space, filename, NUL and a binary object ID.
    while data:
        entry, rest = data.split(b"\0", 1)
        mode, name = entry.split(b" ", 1)
        replay.require(mode in (b"40000", b"100644", b"100755"))
        index.check(name, name=True)
        replay.require(len(rest) >= width // 2)
        data = rest[width // 2:]


def scan(lines, index):
    ids, width = revisions(lines, index)
    with subprocess.Popen(["git", "--no-replace-objects", "cat-file", "--batch"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as git:
        try:
            for oid in ids:
                git.stdin.write(oid.encode() + b"\n")
                git.stdin.flush()
                actual, kind, size = git.stdout.readline().split()
                replay.require(actual.decode() == oid and 0 <= int(size) <= LIMIT)
                data = git.stdout.read(int(size))
                replay.require(len(data) == int(size) and git.stdout.read(1) == b"\n")
                if kind == b"tree":
                    inspect_tree(data, width, index)
                else:
                    replay.require(kind in (b"blob", b"commit", b"tag"))
                    index.check(data)
        finally:
            git.stdin.close()
    replay.require(git.returncode == 0)
    print(f"Replay privacy check passed for {len(ids)} outgoing Git objects.", file=sys.stderr)


def main(action):
    os.umask(0o077)
    common = Path(replay.git("rev-parse", "--git-common-dir")).resolve()
    hook = Path(replay.git("rev-parse", "--git-path", "hooks/pre-push")).absolute()
    replay.require(common.name == ".git" and common.stat().st_uid == os.getuid())
    replay.require(hook.resolve() == common / "hooks/pre-push")
    if action == "protect":
        replay.private(replay.STORE, directory=True)
        WORK.mkdir(mode=0o700, exist_ok=True)
    index = sources(common)
    if action == "protect" and not hook.exists():
        with hook.open("xb") as stream:
            stream.write(HOOK)
        hook.chmod(0o700)
    replay.require(hook.read_bytes() == HOOK and os.access(hook, os.X_OK))
    if action == "workspace":
        print(tempfile.mkdtemp(prefix="run-", dir=WORK))
    elif action == "pre-push":
        scan(sys.stdin, index)
    elif action in ("protect", "guard-status"):
        print("Local replay push guard and private workspace verified.")
    else:
        raise ValueError


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Blocked as error:
        sys.exit(f"Replay privacy check blocked the push ({error}). Review outgoing history locally.")
    except Exception:
        sys.exit("Replay privacy check unavailable. Check installation, hook, enrollment and private files.")
