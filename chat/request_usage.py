"""Per-bridge accounting. Never retain prompts, file paths, responses or exception text."""
from collections import deque
from contextlib import contextmanager
from copy import deepcopy
import json
import re
import secrets
import threading
import time

PATH = 'v1/chat/completions'


class ContextOverflow(ValueError):
    pass


def measure_answer(body, client, guidance_added=False, slot=None):
    try:
        if slot is None:
            slot, = client.request('slots')
        context = slot['n_ctx']
        count = client.request(PATH+'/input_tokens', dict(body, stream=False))['input_tokens']
    except (TypeError, KeyError, ValueError) as exc:
        raise RuntimeError('Invalid model count response.') from exc
    if type(context) is not int or context <= 0 or type(count) is not int or count <= 0:
        raise RuntimeError('Invalid model token count or context window.')
    reserved = body['max_tokens']
    remaining = context-count-reserved
    return dict(object='response.input_tokens', input_tokens=count, context_window=context,
                max_output_tokens=reserved, remaining_tokens=max(0,remaining),
                over_by_tokens=max(0,-remaining), fits=remaining>=0,
                guidance_added=guidance_added)


class History:
    """One user, including concurrent drafts, foreground requests and idle review."""
    def __init__(self):
        self.lock = threading.Lock()
        self.rows = deque(maxlen=16)

    def start(self, client_factory):
        turn = Turn(self.lock, client_factory)
        with self.lock:
            self._expire()
            self.rows.appendleft(turn)
        return turn

    def _expire(self):
        now = time.monotonic()
        while self.rows and now - self.rows[-1].started >= 600:
            self.rows.pop()

    def recent(self):
        with self.lock:
            self._expire()
            return [deepcopy(turn.row) for turn in self.rows]


def _valid(value):
    return type(value) is int and value >= 0


def _actual(event):
    """The pinned server reports fresh and cached tokens separately."""
    result = {}
    usage = event.get('usage')
    if isinstance(usage, dict):
        for field in ('prompt_tokens', 'completion_tokens'):
            if _valid(usage.get(field)):
                result[field] = usage[field]
    timing = event.get('timings')
    if isinstance(timing, dict):
        if _valid(timing.get('prompt_n')) and _valid(timing.get('cache_n')):
            result.update(prompt_tokens=timing['prompt_n']+timing['cache_n'],
                          cached_tokens=timing['cache_n'])
        if _valid(timing.get('predicted_n')):
            result['completion_tokens'] = timing['predicted_n']
    return result


class Turn:
    def __init__(self, lock, client_factory):
        self.lock = lock
        self.client_factory = client_factory
        self.started = time.monotonic()
        self.row = dict(id='chatcmpl-'+secrets.token_hex(12), status='running', steps=[])

    def update(self, **fields):
        with self.lock:
            self.row.update(fields)

    def finish(self, stop, reply):
        with self.lock:
            if self.row['status'] == 'running':
                # A completed XML proposal still needs a decision in Cline.
                if stop == 'length':
                    self.row['status'] = 'cutoff'
                elif self.row.get('client') == 'cline' and re.match(
                        r'\s*<(?:read_file|list_files|search_files|write_to_file|replace_in_file|'
                        r'execute_command|use_mcp_tool|ask_followup_question)>', reply):
                    self.row['status'] = 'tool_requested'
                else:
                    self.row['status'] = 'stop'

    def failed(self, exc):
        with self.lock:
            if self.row['status'] != 'running':
                return
            steps = self.row['steps']
            if isinstance(exc, TimeoutError):
                status = 'timeout'
            elif steps and steps[-1]['status'] in ('cutoff','interrupted','context_overflow','count_failed'):
                status = steps[-1]['status']
            elif isinstance(exc, ValueError):
                status = 'invalid'
            else:
                status = 'error'
            self.row['status'] = status

    def skipped(self, phase, reason, slot):
        step = dict(phase=phase, status=reason)
        if _valid(slot.get('n_ctx')):
            step['context_window'] = slot['n_ctx']
        self._append(step)
        if phase == 'calculator':
            self.update(status=reason)

    def _append(self, step):
        with self.lock:
            self.row['steps'].append(step)

    def check(self, phase, body, client=None, slot=None):
        """Count the exact request after all prompt transformations."""
        step = dict(phase=phase, thinking_tokens=body.get('reasoning_budget_tokens', 0),
                    max_output_tokens=body['max_tokens'], prompt_tokens=None, completion_tokens=None)
        try:
            budget = measure_answer(body, client or self.client_factory(), slot=slot)
        except Exception as exc:
            step['status'] = 'timeout' if isinstance(exc, TimeoutError) else 'count_failed'
            self._append(step)
            raise
        for name in ('input_tokens','context_window','remaining_tokens','over_by_tokens'):
            step[name] = budget[name]
        if not budget['fits']:
            step['status'] = 'context_overflow'
            self._append(step)
            raise ContextOverflow(
                f"{phase.capitalize()} needs {step['over_by_tokens']} fewer input tokens for a "
                f"{step['context_window']}-token window with {step['max_output_tokens']} "
                "reserved for output. Save the goal, confirmed rules and progress. "
                "Request just the required symbol or line range from a large file or tool result.")
        return step

    @contextmanager
    def observe(self, step, cancelled=None):
        """Only read numeric fields and allowlisted stop codes from the existing stream."""
        step['status'] = 'running'
        self._append(step)
        started = time.monotonic()
        status = 'error'
        actual = {}

        def lines(stream):
            nonlocal status
            status = 'interrupted'
            for raw in stream:
                if raw.startswith(b'data: ') and raw.strip() != b'data: [DONE]':
                    event = json.loads(raw[6:])
                    actual.update(_actual(event))
                    for choice in event.get('choices', []):
                        reason = choice.get('finish_reason')
                        if reason:
                            status = {'stop':'stop', 'length':'cutoff'}.get(reason, 'error')
                    if event.get('error'):
                        status = 'error'
                yield raw

        try:
            yield lines
        except TimeoutError:
            status = 'timeout'
            raise
        except (ConnectionResetError, BrokenPipeError, GeneratorExit):
            status = 'interrupted'
            raise
        except Exception:
            if status != 'cutoff':
                status = 'error'
            raise
        finally:
            if cancelled and cancelled():
                status = 'cancelled'
            if 'prompt_tokens' in actual and 'completion_tokens' in actual:
                actual['remaining_after_tokens'] = max(
                    0, step['context_window'] - actual['prompt_tokens'] - actual['completion_tokens'])
            with self.lock:
                step.update(actual, status=status, elapsed_ms=round((time.monotonic()-started)*1000))

    def post(self, phase, send, *, checked=None, cancelled=None):
        @contextmanager
        def call(path, body):
            if path != PATH:
                raise ValueError('Unexpected generation route.')
            step = checked or self.check(phase, body)
            with self.observe(step, cancelled) as lines, send(path,body) as stream:
                yield lines(stream)
        return call

    def infer(self, phase, client, slot, body):
        """Keep the existing cancellable transport for calculation and review."""
        step = self.check(phase, body, client, slot)
        with self.observe(step, client.cancelled) as lines:
            return client.request(PATH, body, lambda stream: client.read(lines(stream)))
