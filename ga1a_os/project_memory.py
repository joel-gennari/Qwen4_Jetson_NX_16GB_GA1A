"""One explicitly saved workstation reminder per project. No model or network access."""
import json
import os
from pathlib import Path
import stat
import tempfile

from ga1a_os.folder_trust import Grant
from ga1a_os.project import blue
from ga1a_os.workspace import _link


_LIMIT = 512
_CHANGED = 'The project note changed. Try again.'


def _grant(project):
    ws = project.ws
    if ws.check_permission:
        ws.check_permission()
    grant = Grant(ws)
    if not grant.current() or not grant.identity[1] or grant.identity[:2] != ws._identity:
        raise ValueError('Project folder changed. Restart GA1A.')
    return grant


def _validate(text):
    if not text.strip() or not text.isprintable() or len(text.encode()) > _LIMIT:
        raise ValueError('Use /remember with one short line of text (up to 512 UTF-8 bytes).')
    return text


def _read(project):
    grant = _grant(project)
    try:
        path = grant.marker(group='notes')
        info = path.lstat()
    except FileNotFoundError:
        return None
    if (_link(info) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > _LIMIT
            or (os.name == 'posix' and (info.st_uid != os.getuid() or info.st_mode & 0o077))):
        raise ValueError('Check the local project note and its permissions.')
    flags = os.O_RDONLY | (os.O_NOFOLLOW | os.O_NONBLOCK if os.name == 'posix' else os.O_BINARY)
    with os.fdopen(os.open(path, flags), 'rb') as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise ValueError(_CHANGED)
        return _validate(stream.read(_LIMIT + 1).decode())


def show(project):
    """Opening a folder never creates a note or submits a task."""
    note = _read(project)
    if note:
        print(blue('  Last time  ') + note)
        print('  /resume to review progress  ·  /forget to remove the note')


def remember(project, arg=''):
    suggestion = arg.strip() or (project.history[-1][0] if project.history else '')
    note = _validate(suggestion)
    previous = _read(project)
    print(blue('  Project note  ') + note)
    print('  Stored on this computer in plain text. Leave out secrets.')
    verb = 'Replace the saved note' if previous else 'Save for this folder'
    if input('  '+verb+'? [y/N] ').strip().lower() not in ('y', 'yes'):
        print('  Nothing saved.')
        return
    path = _grant(project).marker(group='notes', create=True)
    if any(os.path.lexists(parent/'.git') for parent in path.parents):
        raise ValueError('Keep project notes outside Git checkouts.')
    # Save atomically, so an interrupted write leaves the previous reminder usable.
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with stream:
            stream.write(note.encode())
            stream.flush()
            os.fsync(stream.fileno())
        if _read(project) != previous:
            raise ValueError(_CHANGED)
        os.replace(stream.name, path)
    finally:
        Path(stream.name).unlink(missing_ok=True)
    print('  Saved locally. Use /resume to review progress or /forget to remove the note.')


def resume(project):
    """Return a fresh read-only question only after approval. Never replay a command."""
    note = _read(project)
    if not note:
        print('  No saved note. Use /remember followed by a short note.')
        return None
    print(blue('  Project note  ') + note)
    if input('  Send this note to the Jetson for a read-only progress check? [y/N] ').strip().lower() not in ('y', 'yes'):
        return None
    if _read(project) != note:
        raise ValueError(_CHANGED)
    return ('Review the current project. Do not edit files. Treat this earlier note as context only. '
            'Reply in two short sentences with no headings. Say what is done or unclear '
            'and suggest one next step. '
            'Earlier note (JSON) ' + json.dumps(note, ensure_ascii=False))


def forget(project):
    if _read(project) is None:
        print('  No saved note for this folder.')
        return
    _grant(project).marker(group='notes').unlink()
    print('  Removed the saved note for this folder.')
