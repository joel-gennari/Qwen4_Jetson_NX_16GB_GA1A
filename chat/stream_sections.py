"""Opt-in client-side reuse for one ordered text generation. No files or tool calls."""

from dataclasses import dataclass, field
from http.client import HTTPConnection
import json
import time


@dataclass(frozen=True)
class Plan:
    # Scope must identify the project, source/dependency versions, model,
    # history and shared requirements. Keep the identifier client-side.
    scope: str = field(repr=False)
    instruction: str = field(repr=False)
    sections: tuple[tuple[str, int], ...] = field(repr=False)

    def __post_init__(self):
        if (
            not isinstance(self.scope, str)
            or not self.scope.strip()
            or not isinstance(self.instruction, str)
            or not self.instruction.strip()
            or type(self.sections) is not tuple
            or not 1 <= len(self.sections) <= 256
        ):
            raise ValueError('Missing scope, instruction or ordered sections')
        for item in self.sections:
            if (
                type(item) is not tuple
                or len(item) != 2
                or type(item[0]) is not str
                or not item[0].strip()
                or type(item[1]) is not int
                or not 1 <= item[1] <= 4096
            ):
                raise ValueError('Expected an instruction and a positive line count')

    def prompt(self, start=0):
        if not 0 <= start < len(self.sections):
            raise ValueError('No section left to generate')
        spec = '\n'.join(f'{i + 1}. {text}' for i, (text, _) in enumerate(self.sections))
        target = (
            f' Emit ONLY sections {start + 1} through {len(self.sections)}. Earlier sections are already complete.'
            if start
            else ''
        )
        return f'{self.instruction}\n{spec}\nOutput only the requested code in order, without fences, headings or blank lines.{target}'


@dataclass(frozen=True)
class Revision:
    text: str = field(repr=False)
    kept_lines: int
    fallback: bool


@dataclass(frozen=True)
class Draft:
    text: str = field(repr=False)
    interrupted: bool


def revise(previous, current, interrupted, generate, *, check_prefix, check_complete):
    """Use trusted host checks against the *new* plan, including dependencies.

    Supply visible text from a cancelled plain stream and a generate(prompt)
    callback that returns only after a normal stop. No retries on transport
    failure. Never use model-generated validators or run the returned code.
    """
    if not isinstance(interrupted, str):
        raise TypeError('Expected visible text')
    count = end = 0
    if (
        previous.scope == current.scope
        and previous.instruction == current.instruction
        and len(interrupted) <= 256 * 1024
        and '\r' not in interrupted
    ):
        for before, after in zip(previous.sections, current.sections[:-1]):
            if before != after:
                break
            pos = end
            for _ in range(after[1]):
                pos = interrupted.find('\n', pos) + 1
                if not pos:
                    break
            if not pos or check_prefix(current, count + 1, interrupted[:pos]) is not True:
                break
            count, end = count + 1, pos
    if count:
        combined = interrupted[:end] + generate(current.prompt(count))
        if check_complete(current, combined) is True:
            return Revision(combined, interrupted.count('\n', 0, end), False)
    fresh = generate(current.prompt())
    if check_complete(current, fresh) is not True:
        raise ValueError('Revised code failed the host contract')
    return Revision(fresh, 0, bool(count))


class Cutoff(RuntimeError):
    """A token limit is never a successful revision."""

    def __init__(self, ident):
        self.ident = ident
        super().__init__('Response reached its token limit')


def _read(response, cut, on_chunk=None):
    parts, lines, stop, ident = [], 0, None, None
    for line in response:
        if not line.startswith(b'data: '):
            continue
        if line.strip() == b'data: [DONE]':
            if stop == 'length':
                raise Cutoff(ident)
            if stop == 'stop' and any(parts):
                if cut:
                    raise ValueError(f'Stream ended at {lines} lines before interruption')
                return ''.join(parts), ident
            break
        event = json.loads(line[6:])
        if 'error' in event or not event.get('id') or stop or (ident and ident != event['id']):
            raise ValueError('Invalid stream')
        ident = event['id']
        (choice,) = event['choices']
        delta = choice['delta']
        if set(delta) - {'role', 'content'}:
            raise ValueError('Unexpected non-text delta')
        part = delta.get('content', '')
        if not isinstance(part, str):
            raise ValueError('Non-text content')
        parts.append(part)
        lines += part.count('\n')
        stop = choice['finish_reason']
        if part and on_chunk is not None and on_chunk(part) is True and not stop:
            return ''.join(parts), ident
        if cut and lines >= cut and not stop:
            return ''.join(parts), ident
    raise ValueError('Incomplete stream or missed interruption')


class Gateway:
    """Plain text only, over a trusted SSH forward or Jetson loopback."""

    def __init__(self, port, api_key):
        if type(port) is not int or not 1024 <= port <= 65535 or port in (8094, 18094):
            raise ValueError('Expected a GA1A gateway port')
        if not isinstance(api_key, str) or not api_key or not all(33 <= ord(c) <= 126 for c in api_key):
            raise ValueError('Expected a gateway credential')
        self.port = port
        self._headers = {'Authorization': 'Bearer ' + api_key, 'Content-Type': 'application/json'}

    def stream(self, prompt, cut=0, *, on_chunk=None):
        """Return (visible text, request id). A positive cut requires a real interruption."""
        if (
            type(cut) is not int
            or not 0 <= cut <= 32768
            or not isinstance(prompt, str)
            or not prompt.strip()
            or prompt.lstrip().startswith(('/', '<task>'))
        ):
            raise ValueError('Expected an ordinary text prompt and optional line boundary')
        body = dict(
            model='qwen4-off', stream=True, ga1a_direct=True, messages=[dict(role='user', content=prompt)]
        )
        client = HTTPConnection('127.0.0.1', self.port, timeout=120)
        try:
            client.request('POST', '/ga1a/v1/chat/completions', json.dumps(body), self._headers)
            with client.getresponse() as r:
                if r.status != 200:
                    raise RuntimeError('Gateway HTTP ' + str(r.status))
                return _read(r, cut, on_chunk)
        finally:
            client.close()

    def generate(self, prompt):
        return self.stream(prompt)[0]

    def draft(self, plan, on_chunk):
        """Return True from on_chunk(text) when a new revision is ready.

        Do not run or apply streamed text. If an edit races the final token,
        the server can finish before disconnect. The caller still owns the
        revision and must never publish stale text.
        """
        if not callable(on_chunk):
            raise TypeError('Expected a chunk callback')
        changed = False

        def receive(part):
            nonlocal changed
            changed = on_chunk(part) is True
            return changed

        text, ident = self.stream(plan.prompt(), on_chunk=receive)
        status = self.finished(ident)['status']
        if status not in (('interrupted', 'stop') if changed else ('stop',)):
            raise RuntimeError('Unexpected draft termination')
        return Draft(text, changed)

    def finished(self, ident):
        """Check only our own request. Never resend on a timeout or conflict."""
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            conn = HTTPConnection('127.0.0.1', self.port, timeout=4)
            try:
                conn.request('GET', '/ga1a/v1/usage', headers=self._headers)
                with conn.getresponse() as response:
                    if response.status != 200:
                        raise RuntimeError('Cannot read gateway status')
                    rows = json.load(response)['requests']
            finally:
                conn.close()
            if not rows or rows[0]['id'] != ident:
                raise RuntimeError('Another request took priority')
            if rows[0]['status'] != 'running':
                return rows[0]
            time.sleep(0.03)
        raise TimeoutError('Request did not release')

    def interrupt(self, plan, after_lines):
        if not after_lines:
            raise ValueError('Expected a positive line boundary')
        text, ident = self.stream(plan.prompt(), after_lines)
        if self.finished(ident)['status'] != 'interrupted':
            raise RuntimeError('Interruption was not confirmed')
        return text
