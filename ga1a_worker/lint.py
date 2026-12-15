"""Optional pre-proposal diagnostics. Only the worker operator can select Ruff."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

from . import recovery


class Unavailable(Exception):
    """Do not treat a failed tool as an unsuccessful correction."""


def _command(binary, args, data=b''):
    # Redirect diagnostics to a bounded read. Never forward tool output verbatim.
    with tempfile.TemporaryDirectory() as cwd, tempfile.TemporaryFile(dir=cwd) as out:
        try:
            result = subprocess.run([binary, *args], input=data, cwd=cwd, env={}, timeout=5,
                                    stdout=out, stderr=subprocess.DEVNULL)
        except (subprocess.TimeoutExpired, OSError) as exc:
            raise Unavailable from exc
        size = out.tell()
        if size > recovery.MAX_FILE:
            raise Unavailable
        out.seek(0)
        return result.returncode, out.read()


def _findings(binary, text):
    rc, data = _command(binary, ['check', '--isolated', '--no-cache', '--no-fix', '--ignore-noqa',
                                 '--target-version', 'py310', '--select', 'F821,F823',
                                 '--output-format', 'json', '-'], text.encode())
    try:
        rows = json.loads(data, object_pairs_hook=recovery._unique)
        if not isinstance(rows, list) or rc != int(bool(rows)):
            raise Unavailable
        lines = text.split('\n')
        for row in rows:
            code, pos = row['code'], row['location']
            line, column = pos['row'], pos['column']
            match = re.search(r'`([^`]+)`', row['message'])
            if (code not in ('F821', 'F823') or not match or not match[1].isidentifier()
                    or type(line) is not int or not 1 <= line <= len(lines)
                    or type(column) is not int or not 1 <= column <= len(lines[line-1])):
                raise Unavailable
            yield (code, match[1], lines[line-1].strip()), line, column
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        raise Unavailable from exc


def baseline(path, workspace, state, original):
    """Pin the version outside both data directories before reserving a model call."""
    if not path or not Path(path).is_absolute():
        raise Unavailable
    try:
        binary = Path(path).resolve(strict=True)
        info = binary.stat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid not in (0, os.getuid())
                or info.st_mode & 0o6022 or info.st_nlink != 1
                or any(parent.samefile(workspace) or parent.samefile(state) for parent in binary.parents)):
            raise Unavailable
        if _command(binary, ['--version']) != (0, b'ruff 0.14.10\n'):
            raise Unavailable
        # A broken input has no reliable diagnostics to grandfather.
        known = Counter()
        if recovery._syntax(original):
            known.update(key for key, _, _ in _findings(binary, original))
        return binary, info, known
    except (RuntimeError, OSError, ValueError) as exc:
        raise Unavailable from exc


def review(reference, candidate):
    """Keep repeated occurrences separate and tolerate line shifts in old warnings."""
    if len(candidate.encode()) > recovery.MAX_FILE or not recovery._syntax(candidate):
        return [dict(rule='python_syntax')]
    binary, info, previous = reference
    previous = previous.copy()
    now = binary.stat()
    if not os.path.samestat(info, now) or now.st_ctime_ns != info.st_ctime_ns:
        raise Unavailable
    findings = []
    for key, line, column in _findings(binary, candidate):
        if previous[key]:
            previous[key] -= 1
        elif len(findings) < 3:
            code, name, _ = key
            findings.append(dict(rule=code, symbol=name[:64], line=line, column=column))
    return findings
