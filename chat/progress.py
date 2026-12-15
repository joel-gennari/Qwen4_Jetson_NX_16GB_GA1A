"""Save and recover reviewed task progress for one local Git checkout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

from chat.handoff import _unique
from memory import project_memory as storage
from project_context.scope import safe_directory


MAX_RECORD = 64 * 1024
MAX_TASKS = 128
MAX_INPUT = 1024 * 1024
FIELDS = {'goal', 'verified', 'blockers', 'next_step'}
LISTS = {'rules', 'completed', 'dependencies'}
ROWS = {'sources': {'path', 'symbol'}, 'failures': {'approach', 'failure', 'retry_if'},
        'actions': {'step', 'status', 'check', 'recovery'}}
SENSITIVE = re.compile(
    r'(?i)<(?:think|reasoning|analysis)\b|-----BEGIN [^-]*PRIVATE KEY|'
    r'bearer\s+\S+|://[^\s/]+:[^\s/]+@|\b(?:sk-|gh[pousr]_|github_pat_|AKIA|xox[baprs]-)\w{8}|'
    r'(?:passw(?:or)?d|passphrase|secret|api[ _-]?key|token|authorization|cookie)["\x27]?\s*[:=]')


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _text(value):
    key = os.environ.get('GA1A_KEY')
    _require(isinstance(value, str) and value.strip() and not SENSITIVE.search(value)
             and not (key and key in value)
             and not any(c not in '\t\n' and (ord(c) < 32 or 127 <= ord(c) <= 159) for c in value),
             'Use reviewed, nonempty text without credentials, reasoning or control characters.')


def _validate(task):
    _require(isinstance(task, dict) and task.get('pending') is False,
             'Resolve pending decisions first and supply pending=false.')
    _require(FIELDS | {'rules'} <= task.keys() <= FIELDS | LISTS | ROWS.keys() | {'pending'},
             'Expected only the documented progress fields.')
    for key in FIELDS:
        _text(task[key])
    for key in LISTS | ROWS.keys():
        rows = task.get(key, [])
        _require(isinstance(rows, list), 'Expected arrays for rules and progress lists.')
        for row in rows:
            if key in LISTS:
                _text(row)
                continue
            _require(isinstance(row, dict) and row.keys() == ROWS[key], 'Invalid progress entry.')
            for value in row.values():
                _text(value)
            if key == 'actions':
                _require(row['status'] in ('planned', 'started', 'blocked', 'failed', 'done'),
                         'Invalid action status.')
            if key == 'sources':
                path = Path(row['path'])
                _require(not path.is_absolute() and str(path) == row['path'] and path.parts
                         and '..' not in path.parts and '.git' not in path.parts,
                         'A source must be a relative tracked file.')


def _git(root, *args):
    # No index refresh, project hooks, external filters or inherited repository overrides.
    return subprocess.check_output(
        ['git', '--no-optional-locks', '-c', 'core.fsmonitor=false', '-C', str(root), *args],
        stderr=subprocess.DEVNULL, timeout=30,
        env={k: v for k, v in os.environ.items() if not k.startswith('GIT_')})


def _identity(root):
    _require((root / '.git').exists() and not (root / '.git').is_symlink()
             and Path(os.fsdecode(_git(root, 'rev-parse', '--show-toplevel').rstrip(b'\n'))) == root,
             'Select the root of a local Git checkout.')
    key = hashlib.sha256(os.fsencode(root))
    for path in (root, root / '.git'):
        s = path.stat()
        key.update(str((s.st_dev, s.st_ino, getattr(s, 'st_birthtime_ns', None))).encode())
    return key.hexdigest()


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def _file(root, name, approved, excerpt):
    """Fingerprint metadata only, except for explicitly approved tracked sources."""
    path = Path(name)
    try:
        with safe_directory((root / path).parent) as parent:
            info = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            stamp = _stamp(info)
            if not approved:
                return stamp, None
            _require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= MAX_INPUT,
                     'Use a regular, nonempty tracked source of at most 1 MiB.')
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            with os.fdopen(fd, 'rb') as stream:
                _require(stamp == _stamp(os.fstat(fd)), 'Source changed during inspection.')
                raw = stream.read(MAX_INPUT + 1)
                _require(stamp == _stamp(os.fstat(fd)), 'Source changed during inspection.')
            _require(stamp == _stamp(os.stat(path.name, dir_fd=parent, follow_symlinks=False)),
                     'Source changed during inspection.')
            _require(len(raw) == info.st_size and b'\0' not in raw,
                     'Expected an unchanged text source.')
            text = raw.decode('utf-8')
            if excerpt is not None:
                _require(excerpt in text, 'Reviewed excerpt no longer matches the source.')
            return stamp, hashlib.sha256(raw).hexdigest()
    except FileNotFoundError:
        _require(not approved, 'An approved source is missing.')
        return None, None


def _inventory(root):
    revision, ref = _git(root, 'rev-parse', 'HEAD', '--abbrev-ref', 'HEAD').decode().splitlines()
    index = _git(root, 'ls-files', '--stage', '-z')
    others = _git(root, 'ls-files', '--others', '--exclude-standard', '-z')
    return revision, ref, index, others


def _snapshot(root, task, current=None):
    before = _inventory(root)
    revision, ref, index, others = before
    tree = hashlib.sha256(index + b'\0' + others)
    names = set()
    for entry in index.split(b'\0')[:-1]:
        meta, name = entry.split(b'\t', 1)
        mode, _, stage = meta.split()
        _require(stage == b'0' and mode != b'160000',
                 'Resolve conflicts first. Submodules are unsupported.')
        names.add(os.fsdecode(name))
    approved = {row['path'] for row in task.get('sources', [])}
    _require(approved <= names, 'Expected approved sources tracked by Git.')
    if current is not None:
        _require(current.keys() <= approved, 'Only select sources from this checkpoint.')
    sources = {}
    stamps = {}
    for name in sorted(names | set(map(os.fsdecode, others.split(b'\0')[:-1]))):
        stamp, digest = _file(root, name, name in approved, (current or {}).get(name))
        stamps[name] = stamp
        tree.update(str(stamp).encode())
        if digest:
            sources[name] = digest
    _require(before == _inventory(root), 'Git state changed during inspection. Try again.')
    # Git's inventory does not change on an unstaged in-place edit. Recheck
    # the walk after the Git calls, rereading approved sources last so that
    # excerpts cannot rely on a digest from the start of a long scan.
    for name in sorted(stamps, key=approved.__contains__):
        observed = _file(root, name, name in approved, None)
        _require(observed == (stamps[name], sources.get(name)),
                 'Workspace changed during inspection. Try again.')
    return dict(revision=revision, ref=ref, tree=tree.hexdigest(), sources=sources)


def _encoded(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True).encode('utf-8')


def _load(fd, filename, scope, name):
    if fd is None:
        return None
    try:
        info = os.stat(filename, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return None
    _require(info.st_size <= MAX_RECORD and stat.S_ISREG(info.st_mode), 'Invalid progress file.')
    record = storage.read_private(fd, filename)
    checksum = record.pop('checksum', None)
    _require(checksum == hashlib.sha256(_encoded(record)).hexdigest()
             and record.get('version') == 1 and record.get('scope') == scope
             and record.get('name') == name, 'Checkpoint damaged or from another task.')
    _validate(record['task'])
    return record


def progress(project, name, action, data=None, *, replace=None):
    """Return JSON-compatible results. No model calls, project writes or action replay."""
    _require(re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,63}', name), 'Use a short task name.')
    _text(name)
    root = Path(project).expanduser().resolve(strict=True)
    scope = _identity(root)
    base = Path.home().resolve() / '.local/share/qwen4/progress'
    _require(base != root and root not in base.parents and
             not any((p / '.git').exists() for p in (base, *base.parents)),
             'Keep progress outside Git checkouts.')
    filename = scope + '-' + hashlib.sha256(name.encode()).hexdigest() + '.json'
    with storage.private_directory(action == 'save', 'progress') as fd:
        if fd is not None:
            # The entire directory is locked. A previous writer may have died
            # after creating its private temporary file but before the rename.
            for item in os.listdir(fd):
                if re.fullmatch(r'\.[0-9a-f]{32}\.tmp', item):
                    os.unlink(item, dir_fd=fd)
        old = _load(fd, filename, scope, name)
        generation = old['generation'] if old else None
        if action in ('save', 'forget'):
            _require((replace is None or type(replace) is int) and replace == generation,
                     'Review the current checkpoint and supply its generation with --replace.')
        else:
            _require(replace is None, 'Only save and forget accept --replace.')

        if action == 'save':
            _validate(data)
            if old:
                prior = old['task']
                _require(prior['goal'] == data['goal']
                         and data['rules'][:len(prior['rules'])] == prior['rules'],
                         'Preserve the goal and existing rules or create a new task.')
            else:
                _require(len(os.listdir(fd)) < MAX_TASKS, 'Checkpoint limit reached. Forget old tasks.')
            new = dict(version=1, name=name, scope=scope, task=data, generation=(generation or 0)+1,
                       workspace=_snapshot(root, data))
            new['checksum'] = hashlib.sha256(_encoded(new)).hexdigest()
            _require(len(_encoded(new)) <= MAX_RECORD, 'Narrow the checkpoint to 64 KiB.')
            storage.write_private(fd, filename, new)
            return dict(generation=new['generation'])

        _require(old is not None, 'No checkpoint for this task in this checkout.')
        if action == 'forget':
            storage.write_private(fd, filename, None)
            return dict(forgotten=True)
        task = old['task']
        saved = old['workspace']
        result = dict(generation=generation, task=task, revision=saved['revision'])
        if action == 'show':
            return dict(result, workspace=saved, checked=False, filename=filename)
        _require(action in ('resume', 'handoff'), 'Unknown progress action.')
        current = None
        if action == 'handoff':
            _require(isinstance(data, dict) and data.keys() == {'pending', 'current'}
                     and data['pending'] is False and isinstance(data['current'], dict)
                     and data['current'], 'Resolve decisions and supply reviewed current excerpts.')
            current = data['current']
            for value in current.values():
                _text(value)
        _require(_snapshot(root, task, current) == saved, 'Checkout changed. Review with show.')
        if current is not None:
            return dict({k: task[k] for k in FIELDS}, rules=task['rules'], current=current, pending=False)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('save', 'show', 'resume', 'handoff', 'forget'))
    parser.add_argument('name')
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--replace', type=int, help='Expected generation for an update or deletion')
    args = parser.parse_args()
    try:
        data = None
        if args.action in ('save', 'handoff'):
            raw = sys.stdin.buffer.read(MAX_INPUT + 1)
            _require(len(raw) <= MAX_INPUT, 'Input exceeds 1 MiB.')
            data = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique)
        print(json.dumps(progress(args.project, args.name, args.action, data, replace=args.replace)))
    except (OSError, subprocess.SubprocessError, UnicodeError, json.JSONDecodeError, RecursionError):
        parser.error('Cannot verify the private store, Git checkout or input. Check the record.')
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
