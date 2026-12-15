"""Opt-in worker adapter to the raw, single-slot loopback server."""
from dataclasses import dataclass
import http.client
import json
import math
import socket
import threading
import time

from chat.request_usage import measure_answer, PATH


class Unavailable(RuntimeError):
    """A transient transport, slot or provider problem. No response content."""


class Busy(Unavailable):
    pass


class Interrupted(Unavailable):
    pass


class InvalidReply(Unavailable):
    pass


@dataclass(frozen=True)
class Prepared:
    payload: bytes
    input_tokens: int
    context: int


class LocalModel:
    """No redirects, proxies, tool calls, saved streams or automatic retries."""

    def __init__(self, port=8094, timeout=480):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError('Invalid local port')
        if type(timeout) not in (int, float) or not 0 < timeout <= 1800:
            raise ValueError('Invalid deadline')
        self.port = port
        self.timeout = timeout

    def request(self, path, data=None, *, cancelled=None):
        if path not in {'slots', PATH, PATH+'/input_tokens'}:
            raise ValueError('Unsupported endpoint')
        if data is not None and not isinstance(data, bytes):
            data = json.dumps(data, allow_nan=False).encode()
        if data is not None and len(data) > 4 * 1024 * 1024:
            raise ValueError('Reduce the supplied context')
        limit = self.timeout if path == PATH else min(15, self.timeout)
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=limit)
        stop = threading.Event()
        aborted = threading.Event()
        deadline = time.monotonic() + limit

        def watch(sock):
            # Reading a header can block during prompt processing, before any output.
            while not stop.wait(0.1):
                try:
                    if time.monotonic() < deadline and not (cancelled and cancelled()):
                        continue
                except Exception:
                    pass  # Losing the controller revokes permission to continue.
                aborted.set()
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                return

        watcher = None
        if cancelled and cancelled():
            raise Interrupted('Worker request withdrawn')
        try:
            conn.connect()
            watcher = threading.Thread(target=watch, args=(conn.sock,), daemon=True)
            watcher.start()
            conn.request('GET' if data is None else 'POST', '/'+path, data,
                         {'Content-Type': 'application/json', 'Connection': 'close'})
            with conn.getresponse() as response:
                if response.status in (429, 503):
                    raise Busy('Wait for the model slot')
                if response.status != 200:
                    raise Unavailable('Model request rejected')
                raw = response.read(4 * 1024 * 1024 + 1)
                if len(raw) > 4 * 1024 * 1024:
                    raise InvalidReply('Oversize model response')
                result = json.loads(raw)
        except (OSError, http.client.HTTPException, ValueError, RecursionError):
            if aborted.is_set():
                raise Interrupted('Worker request withdrawn or expired') from None
            raise Unavailable('Local model unavailable') from None
        finally:
            stop.set()
            conn.close()
            if watcher:
                watcher.join(timeout=0.5)
        if aborted.is_set() or (cancelled and cancelled()):
            raise Interrupted('Worker request withdrawn or expired')
        return result

    def idle(self):
        slots = self.request('slots')
        if (not isinstance(slots, list) or len(slots) != 1 or not isinstance(slots[0], dict)
                or type(slots[0].get('n_ctx')) is not int or slots[0]['n_ctx'] <= 0):
            raise Unavailable('Expected one configured model slot')
        if slots[0].get('is_processing') is not False:
            raise Busy('Wait for the model slot')
        return slots[0]

    def prepare(self, messages, *, max_tokens=3072, thinking=512):
        if (type(max_tokens) is not int or not 1 <= max_tokens <= 16384
                or type(thinking) is not int or not 0 <= thinking < max_tokens):
            raise ValueError('Invalid generation budget')
        slot = self.idle()
        body = dict(model='qwen4', messages=messages, stream=False, cache_prompt=True,
                    temperature=0, seed=1, max_tokens=max_tokens,
                    chat_template_kwargs={'enable_thinking': bool(thinking)})
        if thinking:
            body['reasoning_budget_tokens'] = thinking
        try:
            count = measure_answer(body, self, slot=slot)
        except Unavailable:
            raise
        except RuntimeError:
            raise Unavailable('Could not count rendered request') from None
        if not count['fits']:
            raise ValueError('Reduce context or split this step')
        return Prepared(json.dumps(body, allow_nan=False).encode(), count['input_tokens'], slot['n_ctx'])

    def complete(self, prepared, *, cancelled=None):
        if self.idle()['n_ctx'] != prepared.context:
            raise Busy('Model context changed during preparation')
        started = time.monotonic()
        reply = self.request(PATH, prepared.payload, cancelled=cancelled)
        try:
            choice, = reply['choices']
            message = choice['message']
            text = message['content']
            if (choice['finish_reason'] != 'stop' or not isinstance(text, str) or not text.strip()
                    or message.get('tool_calls') or message.get('function_call')
                    or '<think>' in text or '</think>' in text):
                raise InvalidReply('Missing, incomplete or unsupported response')
            timing = reply.get('timings') or {}
            tokens = timing.get('predicted_n', (reply.get('usage') or {}).get('completion_tokens'))
            elapsed = timing.get('predicted_ms')
            stats = dict(input_tokens=prepared.input_tokens, context=prepared.context,
                         wall_s=round(time.monotonic()-started, 5))
            if type(tokens) is int and tokens > 0:
                stats['tokens'] = tokens
                if type(elapsed) in (float, int) and math.isfinite(elapsed) and elapsed > 0:
                    stats['generation_ms'] = elapsed
            return text, stats
        except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
            raise InvalidReply('Invalid model response') from None
