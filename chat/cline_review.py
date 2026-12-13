"""One private, read-only warning for a finished Cline XML result."""
import re
import threading
import time

import idle_checks
from idle_review import QUIET, TTL


def result(reply):
    """A clean stop can also be a tool request. Require a single final result."""
    match = re.fullmatch(r'\s*<attempt_completion>\s*<result>(.*?)</result>\s*</attempt_completion>\s*',
                         reply, re.S)
    if not match:
        return
    answer = match[1].strip()
    if not answer or len(answer)>16000 or re.search(r'</?(?:attempt_completion|result|command)\b',answer):
        return
    return answer


class Review:
    def __init__(self, enabled=True, notify=None):
        self.enabled = enabled
        self.notify = notify
        self.lock = threading.Lock()
        self.timer = None
        self.deadline = 0
        self.state = 'waiting' if enabled else 'off'
        self.finding = None
        self.closed = False

    def _clear(self):
        if self.timer:
            self.timer.cancel()
        self.timer = None
        self.finding = None
        self.deadline = 0
        self.state = 'waiting' if self.enabled else 'off'

    def cancel(self, close=False):
        with self.lock:
            self.closed |= close
            self._clear()

    def status(self):
        with self.lock:
            if self.deadline and time.monotonic() >= self.deadline:
                self._clear()
            return dict(state=self.state, finding=self.finding)

    def queue(self, question, answer):
        if not self.enabled or not question or not answer or len(question)>20000:
            return
        with self.lock:
            if self.closed:
                return
            self._clear()
            self.state = 'queued'
            self.deadline = time.monotonic()+TTL
            timer = threading.Timer(QUIET, self._inspect, args=(question,answer))
            timer.daemon = True
            self.timer = timer
            try:
                timer.start()
            except RuntimeError:
                self._clear()

    def _inspect(self, question, answer):
        worker = threading.current_thread()
        with self.lock:
            if worker is not self.timer:
                return
            self.state = 'checking'
        try:
            finding = idle_checks.inspect_answer(question,answer)
            state = 'finding' if finding else 'inconclusive'
        except Exception:
            finding, state = None,'unavailable'
        # Never block a new request on analysis. Drop any superseded result.
        with self.lock:
            if worker is not self.timer:
                return
            if time.monotonic() >= self.deadline:
                return self._clear()
            self.finding, self.state = finding,state
            # Release both input strings when this thread finishes.
            self.timer = threading.Timer(self.deadline-time.monotonic(), self.cancel_if_current)
            self.timer.daemon = True
            try:
                self.timer.start()
            except RuntimeError:
                return self._clear()
        if finding and self.notify and self.status()['finding'] is finding:
            self.notify()

    def cancel_if_current(self):
        with self.lock:
            if threading.current_thread() is self.timer:
                self._clear()
