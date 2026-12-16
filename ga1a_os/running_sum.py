"""One disposable editor buffer for explicit, decimal integer additions."""
import re

START = re.compile(r'calculate[ \t]+', re.ASCII | re.IGNORECASE)
TERM = re.compile(r'[ \t]*([0-9]{1,128})[ \t]*(\+|[=?]?\Z)')


class RunningSum:
    """Keep a subtotal only through the last complete '+' in this prompt."""

    def __init__(self):
        self.clear()

    def clear(self):
        self.prefix = ''
        self.subtotal = 0
        self.answer = None

    def update(self, text):
        self.answer = None
        start = START.match(text)
        if not start or len(text) > 4096:
            self.clear()
            if len(text) == 9 and text.lower() == 'calculate':
                return 'Calculate', ['Type an expression or a question.']
            return None

        # A new digit may extend the last number. Reparse that term, but reuse
        # earlier operands only when their entire source still matches.
        if self.prefix and text.startswith(self.prefix):
            pos, total = len(self.prefix), self.subtotal
        else:
            self.clear()
            pos, total = start.end(), 0
        saved = len(self.prefix)
        while pos < len(text):
            term = TERM.match(text, pos)
            if term is None:
                self.clear()
                return None
            total += int(term[1], 10)
            if term[2] != '+':
                if saved:
                    self.prefix = text[:saved]
                self.answer = str(total)
                return 'Exact sum', [self.answer]
            pos = saved = term.end()
            self.subtotal = total
        if saved:
            self.prefix = text[:saved]
            return 'Subtotal', [str(total) + '   ·   Waiting for the next number']
        return None
