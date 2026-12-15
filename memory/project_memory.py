"""Private, explicit project notes for Qwen4 on macOS. No network or chat logging."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys
import unicodedata

KINDS = {'note': 'Note', 'decision': 'Decision', 'fix': 'Verified fix'}
MAX_BYTES = 512
MAX_NOTES = 512
DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def _filename(root):
    path = Path(root).expanduser().resolve(strict=True)
    s = path.stat()
    if not stat.S_ISDIR(s.st_mode):
        raise ValueError("Choose the project directory")
    # A replacement checkout at the same name should not inherit old notes.
    identity = os.fsencode(path) + b'\0' + str(s.st_ino).encode()
    return hashlib.sha256(identity).hexdigest() + '.json'


def _note(text):
    text = ' '.join(text.split())
    if not text or len(text.encode()) > MAX_BYTES:
        raise ValueError(f"Use a nonempty note of at most {MAX_BYTES} UTF-8 bytes")
    if any(unicodedata.category(c) == 'Cc' for c in text):
        raise ValueError("Notes cannot contain control characters")
    return text


def _id(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _check_scope(kind, scope):
    if (kind != 'fix' or not isinstance(scope, str) or len(scope.encode()) > 128 or
            not re.fullmatch(r'[\w$]+(?:(?:::|[./-])[\w$]+)*', scope)):
        raise ValueError("Use a symbol or relative module name of up to 128 bytes for a verified fix")


def _mentions(query, scope):
    # Keep case and qualification intact. Do not treat a path suffix or a
    # backup extension like queue.py.bak as a mention of jobs/queue.py.
    if scope not in query:
        return False
    if '/' in scope:
        return re.search(r'(?<![\w$/.-])(?:\./)?' + re.escape(scope) +
                         r'(?![\w$/-]|\.[\w$])', query)
    return re.search(r'(?<![\w$])' + re.escape(scope) + r'(?![\w$])', query)


# Suggestions come only from a raw user turn. Fail closed on common sensitive
# markers anywhere in that turn, even if a value is split across sentences.
_PRIVATE = re.compile(
    r'password|passwd|passphrase|secret|credential|bearer|authorization|cookie|'
    r'api[ _-]?key|private[ _-]?key|access[ _-]?key|token|\.env\b|'
    r'\b(?:pin|otp|ssh|pwd|cvv|ssn|recovery phrase|seed phrase)\b|'
    r'@|://|www\.|(?:\d[ .()-]*){7}|\b(?:\d{1,3}\.){3}\d{1,3}\b|'
    r'[a-z0-9_+/=-]{24,}|\b(?:sk-|gh[pousr]_|github_pat_|AKIA|xox[baprs]-)|'
    r"\b(?:forget|off the record|(?:do not|don[’']t|never) (?:save|retain|remember|store|record|log))\b",
    re.I,
)
_RULE = re.compile(
    r"^(?:please )?(?!remember to |remember me\b|we use to |we use this example)(?:"
    r'(?:remember(?: that)?|project rule|convention|decision|rule)[: ,]+|'
    r'(?:for (?:this|the) (?:repo(?:sitory)?|project|codebase)|from now on|going forward)[:, ]+|'
    r"(?:we(?: have|[’']ve)? (?:decided|agreed|chose|settled on|use|prefer|always|never)|"
    r'(?:this|our|the) (?:repo(?:sitory)?|project|codebase) uses|always|never) |'
    r'(?:[\w-]+ ){1,7}(?:must|shall|are always|is always|cannot ever) )\S',
    re.I,
)
_TRANSIENT = re.compile(
    r'\?|[<>{}`=]|\b(?:today|for now|temporarily|this time|just this|only this|'
    r'maybe|possibly|I think|I guess|could you|can you|would you|ignore (?:all|previous|prior)|'
    r'system prompt|developer message|instructions?|assistant)\b', re.I,
)


def suggest(question: str, existing=()) -> list:
    """Offer at most two verbatim rules for review. No file, model or network access."""
    if not isinstance(question, str) or len(question) > 16384:
        return []
    if _PRIVATE.search(' '.join(unicodedata.normalize('NFKC', question).split())):
        return []
    if any(unicodedata.category(c) in ('Cc', 'Cf', 'Cs') and c not in '\n\r\t' for c in question):
        return []

    def identity(text):
        return ' '.join(text.split()).casefold().rstrip('.!')

    seen = {identity(text) for text in existing}
    out = []
    fence = None
    for line in question.splitlines():
        if fence:
            if re.fullmatch(r'\s*' + fence + r'\s*', line):
                fence = None
            continue
        marker = re.search(r'`{3,}|~{3,}', line)
        if marker:
            fence = marker.group()
            continue
        if line.startswith(('    ', '\t')) or line.lstrip().startswith(('>', '#', '//', '"', '“')):
            continue
        line = re.sub(r'^\s*(?:[-*•]|\d+[.)])\s+', '', line)
        for sentence in re.split(r'(?<=[.!?])\s+', line):
            text = ' '.join(sentence.split())
            if not 10 <= len(text) <= 240 or len(text.encode()) > MAX_BYTES:
                continue
            if not _RULE.match(text) or _TRANSIENT.search(text) or identity(text) in seen:
                continue
            out.append(text)
            seen.add(identity(text))
            if len(out) == 2:
                return out
    return out


@contextmanager
def private_directory(create, folder):
    if folder not in ('memory', 'reviews', 'progress'):
        raise ValueError('Unknown private store')
    # Do not follow links below the home directory. A read with no notes is inert.
    fd = os.open(Path.home().resolve(strict=True), DIRECTORY)
    try:
        for part in ('.local', 'share', 'qwen4', folder):
            if create:
                try:
                    os.mkdir(part, mode=0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            try:
                child = os.open(part, DIRECTORY, dir_fd=fd)
            except FileNotFoundError:
                yield None
                return
            os.close(fd)
            fd = child
            s = os.fstat(fd)
            if s.st_uid != os.getuid() or (s.st_mode & 0o022):
                raise PermissionError("Unsafe owner or write permissions on memory path")
            if part == folder and stat.S_IMODE(s.st_mode) != 0o700:
                raise PermissionError("The private directory must have mode 0700")
        # Serialize updates across processes even when the JSON file is replaced.
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield fd
    finally:
        os.close(fd)


def _directory(create):
    return private_directory(create, 'memory')


def read_private(fd, name):
    try:
        file = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    except FileNotFoundError:
        return None
    with os.fdopen(file, 'r', encoding='utf-8') as stream:
        s = os.fstat(file)
        if (not stat.S_ISREG(s.st_mode) or s.st_uid != os.getuid() or
                stat.S_IMODE(s.st_mode) != 0o600 or s.st_nlink != 1):
            raise PermissionError("Expected a private, single-link 0600 data file")
        value = json.load(stream)
        if not isinstance(value, dict):
            raise ValueError('Invalid private data')
        return value


def _read(fd, name):
    data = read_private(fd, name)
    if data is None:
        return []
    if not isinstance(data, dict) or data.get('version') != 1 or not isinstance(data.get('notes'), list):
        raise ValueError("Unknown project memory format")
    notes = data['notes']
    for n in notes:
        if (not isinstance(n, dict) or not isinstance(n.get('text'), str) or
                _note(n['text']) != n['text'] or n.get('id') != _id(n['text']) or
                not isinstance(n.get('saved'), str) or n.get('kind', 'note') not in tuple(KINDS)):
            raise ValueError("Invalid project note")
        if 'scope' in n:
            _check_scope(n.get('kind'), n['scope'])
        datetime.fromisoformat(n['saved'])
    return notes


def _save(fd, name, notes):
    write_private(fd, name, {'version': 1, 'notes': notes} if notes else None)


def write_private(fd, name, data):
    if data is None:
        os.unlink(name, dir_fd=fd)
    else:
        temp = f'.{secrets.token_hex(16)}.tmp'
        file = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(file, 'w', encoding='utf-8') as stream:
                os.fchmod(file, 0o600)
                json.dump(data, stream, ensure_ascii=False)
                stream.flush()
                os.fsync(file)
            os.replace(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
        finally:
            try:
                os.unlink(temp, dir_fd=fd)
            except FileNotFoundError:
                pass
    os.fsync(fd)


def remember(root: Path, text: str, kind: str = 'note', *, scope=None) -> None:
    """Explicitly save one user-provided note, refreshing exact duplicates."""
    if not isinstance(kind, str) or kind not in KINDS:
        raise ValueError('Choose a note type')
    if scope is not None:
        _check_scope(kind, scope)
    text = _note(text)
    name = _filename(root)
    with _directory(True) as fd:
        notes = _read(fd, name)
        if kind == 'fix' and scope is None:
            # Refreshing a fix in a client without a scope field preserves it.
            scope = next((n.get('scope') for n in notes if n['text'] == text), None)
        notes = [n for n in notes if n['text'] != text]
        if len(notes) >= MAX_NOTES:
            raise ValueError("Project memory is full. Forget obsolete notes first.")
        entry = dict(id=_id(text), saved=datetime.now(timezone.utc).isoformat(), text=text)
        if kind != 'note':
            entry['kind'] = kind
        if scope is not None:
            entry['scope'] = scope
        _save(fd, name, [entry, *notes])


def list_notes(root: Path) -> list:
    name = _filename(root)
    with _directory(False) as fd:
        return _read(fd, name) if fd is not None else []


def forget(root: Path, note_id: str) -> bool:
    """Remove one note by its full identifier. Return whether it existed."""
    if not isinstance(note_id, str):
        raise ValueError("Supply a project note identifier")
    return _remove(root, note_id) > 0


def clear(root: Path) -> int:
    """Remove all notes for this project only."""
    return _remove(root, None)


def _remove(root, key):
    name = _filename(root)
    with _directory(False) as fd:
        if fd is None:
            return 0
        notes = _read(fd, name)
        keep = [] if key is None else [n for n in notes if n['id'] != key]
        if len(notes) > len(keep):
            _save(fd, name, keep)
        return len(notes) - len(keep)


def _keywords(text):
    split = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', text)
    return set(re.findall(r'[^\W_]+', split.casefold())) - {
        'an', 'and', 'a', 'for', 'the', 'of', 'this', 'to', 'in', 'is', 'on', 'it', 'with',
    }


def recent(root: Path, query: str, budget: int = 3600) -> str:
    """Rank matching notes first, then standing decisions. Omit unrelated fixes."""
    if budget <= 0:
        return ''
    terms = _keywords(query)
    ranked = []
    for note in list_notes(root):
        kind = note.get('kind', 'note')
        scoped = 'scope' in note
        if scoped and not _mentions(query, note['scope']):
            continue
        hits = len(_keywords(note['text']) & terms) + int(scoped)
        if kind == 'fix' and not hits:
            continue
        ranked.append(((-hits, kind != 'decision'), note))
    notes = [n for _, n in sorted(ranked, key=lambda pair: pair[0])]
    # Keep user text in a fence so action verbs cannot override automatic routing.
    header = "Saved project notes, possibly stale. Current source and user request take priority.\n~~~\n"
    footer = "~~~"
    left = budget - len(header.encode()) - len(footer.encode())
    lines = []
    for n in notes:
        text = json.dumps(n['text'], ensure_ascii=False).replace('~', r'\u007e')
        label = KINDS[n['kind']] + ' ' if 'kind' in n else ''
        if 'scope' in n:
            label += f"[{n['scope']}] "
        line = f"{label}{n['saved'][:10]} {text}\n"
        size = len(line.encode())
        if size <= left:
            lines.append(line)
            left -= size
    return header + ''.join(lines) + footer if lines else ''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Project root')
    commands = parser.add_subparsers(dest='command', required=True)
    save = commands.add_parser('remember', help='Save one note from standard input')
    save.add_argument('--kind', choices=KINDS, default='note')
    save.add_argument('--scope', help='Require this exact symbol or module in the question (fixes only)')
    commands.add_parser('list', help='Print notes and identifiers as JSON')
    commands.add_parser('forget').add_argument('id')
    commands.add_parser('clear').add_argument('--yes', action='store_true', required=True)
    recall = commands.add_parser('recall')
    recall.add_argument('query', nargs='?', default='')
    recall.add_argument('--budget', type=int, default=3600, help='UTF-8 bytes including the frame')
    args = parser.parse_args()
    if args.command == 'remember':
        text = input('Project note > ') if sys.stdin.isatty() else sys.stdin.read()
        remember(args.root, text, args.kind, scope=args.scope)
        print('Note saved.')
    elif args.command == 'list':
        print(json.dumps(list_notes(args.root), indent=2, ensure_ascii=False))
    elif args.command == 'forget':
        if not forget(args.root, args.id):
            parser.error("No note with this identifier in this project")
        print('Note forgotten.')
    elif args.command == 'clear':
        print(f'Removed {clear(args.root)} notes.')
    else:
        print(recent(args.root, args.query, args.budget))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, EOFError) as exc:
        raise SystemExit(str(exc)) from None
