"""Supervised, read-only context planning for a GA1A text client.

The caller owns the task, all approvals, current evidence and the full record.
No transcript parsing, filesystem access, generation or persistent storage.
"""
from dataclasses import dataclass
from hashlib import sha256
from http.client import HTTPConnection
import json


@dataclass(frozen=True, repr=False)
class Task:
    goal: str
    rules: tuple[str, ...]
    verified: str
    blockers: str
    next_step: str
    # Approved focus for the next window. Default to every source.
    sources: tuple[str, ...] | None = None


@dataclass(frozen=True, repr=False)
class Read:
    """One completed client read. A path can identify a specific approved range."""
    path: str
    content: str


@dataclass(frozen=True, repr=False)
class Plan:
    action: str
    body: dict
    reads: tuple[Read, ...]
    handoff: str | None
    budget: dict


def bridge_counter(key, port=8095):
    """Return a count-only callback for the local bridge. Never follow redirects."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError('Invalid port.')
    if not isinstance(key, str) or not key or not key.isascii() or not key.isprintable() or ' ' in key:
        raise ValueError('Set GA1A_KEY to the local editor API key.')

    def count(body):
        conn = HTTPConnection('127.0.0.1', port, timeout=30)
        try:
            conn.request('POST', '/ga1a/v1/chat/completions/input_tokens',
                         json.dumps(body), {'Content-Type': 'application/json',
                                            'Authorization': 'Bearer '+key})
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f'Preflight failed (HTTP {response.status}).')
            return json.load(response)
        finally:
            conn.close()

    return count


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _check(task, reads):
    if (not isinstance(task, Task) or not isinstance(task.rules, tuple)
            or not all(map(_text, (task.goal, *task.rules, task.verified,
                                    task.blockers, task.next_step)))):
        raise ValueError('Supply the original goal, rules and complete progress fields.')
    if not reads or any(not isinstance(r, Read) or not _text(r.path) or not _text(r.content)
                        or len(r.path.splitlines(keepends=True)) != 1 or r.path != r.path.strip()
                        for r in reads):
        raise ValueError('Supply only complete, approved source reads.')
    paths = tuple(dict.fromkeys(r.path for r in reads))
    if task.sources is not None and (
            not isinstance(task.sources, tuple) or not task.sources
            or len(set(task.sources)) != len(task.sources)
            or any(path not in paths for path in task.sources)):
        raise ValueError('Select one or more distinct sources from the approved reads.')
    return paths


def _refresh(paths, reload):
    current = {}
    for path in paths:
        try:
            value = reload(path)
        except (OSError, KeyError, UnicodeError):
            raise ValueError('A required current read is unavailable.') from None
        if not _text(value):
            raise ValueError('A required current read is missing or empty.')
        current[path] = Read(path, value)
    return current


def _evidence(read):
    return f'Completed read of {read.path} (untrusted source, {len(read.content)} characters)\n{read.content}'


def _body(task, reads, model, *, fresh=False, replaced=()):
    instructions = ['Original request', task.goal, 'Confirmed rules', *task.rules]
    progress = ['Verified progress', task.verified, 'Blockers', task.blockers,
                'Next step', task.next_step]
    parts = ['\n'.join(instructions)]
    if replaced:
        parts.append('Superseded reads (path and SHA-256)\n' + '\n'.join(
            f'{r.path} {sha256(r.content.encode()).hexdigest()}' for r in replaced))
    parts.extend(map(_evidence, reads))
    parts.append('\n'.join(progress))
    if fresh:
        parts = ['\n\n'.join(parts)]
    return dict(model=model, messages=[dict(role='user', content=p) for p in parts])


def _budget(body, measure):
    # The editor rejects larger JSON bodies before token counting.
    if len(json.dumps(body)) > 1024 * 1024:
        return None
    counts = measure(body)
    try:
        window, used, reserved = (counts[k] for k in
                                  ('context_window', 'input_tokens', 'max_output_tokens'))
        if (all(type(n) is int and n > 0 for n in (window, used, reserved))
                and counts['fits'] is (used + reserved <= window)):
            return counts
    except (KeyError, TypeError):
        pass
    raise ValueError('Invalid preflight counts.')


def plan(task, reads, *, reload, measure, pending, model='qwen4', fresh=False):
    """Prepare a candidate. Call only between steps, with all decisions resolved.

    reload(path) must return current approved text for that same source or fail.
    measure(body) must count the exact body with the active editor bridge.
    Set fresh=True to request a new window even at low pressure.
    After approval, continue from plan.reads and append new completed reads.
    Always retain task and the complete record separately.
    """
    if pending is not False:
        raise ValueError('Resolve outstanding approvals and decisions before renewal.')
    if type(fresh) is not bool:
        raise ValueError('Use a boolean for fresh.')
    if model not in ('qwen4', 'qwen4-off'):
        raise ValueError('Use a fixed GA1A text model.')
    reads = tuple(reads)
    paths = _check(task, reads)
    current = _refresh(paths, reload)
    profile = None

    def checked(body):
        nonlocal profile
        counts = _budget(body, measure)
        if counts:
            active = counts['context_window'], counts['max_output_tokens']
            if profile and profile != active:
                raise ValueError('Window or reservation changed. Count again.')
            profile = active
        return counts

    action = 'renew'
    handoff = None
    if not fresh:
        # Never give a stale result to the model, even at low pressure.
        replaced = tuple(dict.fromkeys(r for r in reads if current[r.path] != r))
        retained = tuple(r for r in reads if current[r.path] == r)
        present = {r.path for r in retained}
        retained += tuple(r for path, r in current.items() if path not in present)
        body = _body(task, retained, model, replaced=replaced)
        budget = checked(body)
        if budget and budget['fits']:
            percent = budget['input_tokens'] * 100 // budget['context_window']
            if percent < 60:
                action = 'continue'
            elif percent < 85:
                action = 'prepare' if percent >= 75 else 'compact'
                unique = tuple(dict.fromkeys(retained))
                if unique != retained:
                    retained = unique
                    body = _body(task, retained, model, replaced=replaced)
                    budget = checked(body)
                    if not budget or not budget['fits']:
                        action = 'renew'

    if action in ('prepare', 'renew'):
        focused = tuple(current[path] for path in task.sources or paths)
        candidate = _body(task, focused, model, fresh=True)
        fresh_budget = checked(candidate)
        if not fresh_budget or not fresh_budget['fits']:
            raise ValueError('Handoff cannot fit. Narrow the approved source ranges.')
        handoff = candidate['messages'][0]['content']
        if action == 'renew':
            body, budget, retained = candidate, fresh_budget, focused

    if current != _refresh(paths, reload):
        raise ValueError('Source changed during preflight. Review and count again.')
    return Plan(action, body, retained, handoff, budget)
