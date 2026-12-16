"""One disposable editor buffer for bounded exact arithmetic."""
from fractions import Fraction
import operator
import re

START = re.compile(r'calculate[ \t]+', re.ASCII | re.IGNORECASE)
TERM = re.compile(r'[ \t]*([0-9]{1,128})[ \t]*(\+|[=?]?\Z)')


# Numbers and binary operators only. No Python syntax, names or floating point.
NUMBER = re.compile(r'(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)')
OPS = {'+': operator.add, '-': operator.sub, '*': operator.mul, '/': operator.truediv}
SYMBOLS = str.maketrans('×÷−', '*/-')
DATE = re.compile(r'(?:[0-9]{4}([/-])[0-9]{1,2}\1[0-9]{1,2}|'
                  r'[0-9]{1,2}([/-])[0-9]{1,2}\2[0-9]{4}|[0-9]{2}/[0-9]{2}/[0-9]{2})[=?]?')


def render(value):
    """Show terminating decimals exactly, otherwise keep the reduced fraction."""
    if value.denominator == 1:
        return str(value.numerator)
    scale = 1
    for places in range(1, 129):
        scale *= 10
        if scale % value.denominator == 0:
            digits = str(abs(value.numerator) * scale // value.denominator).zfill(places + 1)
            return ('-' if value < 0 else '') + digits[:-places] + '.' + digits[-places:]
    return str(value)


def arithmetic(source, explicit):
    source = source.translate(SYMBOLS)
    if not explicit and DATE.fullmatch(source):
        return None
    if source.endswith(('?', '=')):
        source = source[:-1]
    source = source.replace('\t', ' ').strip(' ')
    if not source or re.search(r'[^0-9. +*/()\-]', source):
        return None

    pos = operations = 0
    undefined = False

    def peek():
        nonlocal pos
        while pos < len(source) and source[pos] == ' ':
            pos += 1
        return source[pos:pos+1]

    def factor(depth):
        nonlocal pos
        if depth > 32:
            raise ValueError
        negative = peek() == '-'
        if negative:
            pos += 1
        if peek() == '(':
            pos += 1
            value = expression(depth+1)
            if peek() != ')':
                raise ValueError
            pos += 1
        else:
            match = NUMBER.match(source, pos)
            if not match or len(match[0].replace('.', '')) > 128:
                raise ValueError
            value = Fraction(match[0])
            pos = match.end()
        if negative:
            value = -value
        return value

    def expression(depth=0, product=False):
        nonlocal pos, operations, undefined
        value = factor(depth)
        while (op := peek()) in OPS:
            if product and op in ('+', '-'):
                break
            operations += 1
            pos += 1
            # For multiplication/division consume just one factor. For
            # addition/subtraction consume the entire product on the right.
            right = expression(depth, product=True) if op in ('+', '-') else factor(depth)
            if op == '/' and not right:
                # Still validate the entire expression before claiming the turn.
                undefined = True
            elif not undefined:
                value = OPS[op](value, right)
            if max(value.numerator.bit_length(), value.denominator.bit_length()) > 2048:
                raise ValueError
        return value

    value = expression()
    if peek() or not (explicit or operations):
        return None
    return 'Cannot divide by zero.' if undefined else render(value)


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
        if not text or len(text) > 4096 or (not start and text[0] not in '0123456789.-−('):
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
            pos, total = start.end() if start else 0, 0
        saved = len(self.prefix)
        while pos < len(text):
            term = TERM.match(text, pos)
            if term is None:
                self.clear()
                source = text[start.end():] if start else text
                try:
                    self.answer = arithmetic(source, bool(start))
                except ValueError:
                    if source.endswith(('*', '/', '×', '÷', '-', '−', '+', '(')):
                        return 'Calculating', ['Waiting for the next number']
                if self.answer is None:
                    return None
                return 'Exact calculation', [self.answer]
            total += int(term[1], 10)
            if term[2] != '+':
                if saved:
                    self.prefix = text[:saved]
                elif not start:
                    return None
                self.answer = str(total)
                return 'Exact sum', [self.answer]
            pos = saved = term.end()
            self.subtotal = total
        if saved:
            self.prefix = text[:saved]
            return 'Subtotal', [str(total) + '   ·   Waiting for the next number']
        return None
