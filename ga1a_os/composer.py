"""Inline GA1A input and a live preview. Leave the main terminal buffer intact."""
from bisect import bisect_right
import os
import re
import select
import sys
import termios
import tty
import unicodedata as ud


ESC = '\x1b'
CSI = ESC + '['
PASTE = CSI + '200~'
RETURN = ('\r', '\n')


def colour(text, shade):
    if 'NO_COLOR' in os.environ:
        return text
    return f'{CSI}38;5;{shade}m{text}{CSI}0m'


def highlight_prompt(row, token, offset=0):
    """Colour only the visible part of a leading prompt, after wrapping."""
    start, end = max(0, -offset), min(len(row), len(token) - offset)
    if start >= end:
        return row
    return row[:start] + colour(row[start:end], 220) + row[end:]


def clean(text):
    # Only our renderer can produce terminal control sequences.
    return ''.join(c for c in text if c in '\n\t\u200d' or ud.category(c) not in ('Cc', 'Cf', 'Cs'))


def clusters(text):
    """Keep combining accents, emoji modifiers, joined emoji and flag pairs together."""
    parts = []
    for c in text:
        if (parts and parts[-1] not in ('\n', '\t') and c not in '\n\t'
                and (ud.category(c).startswith('M') or c == '\u200d' or parts[-1].endswith('\u200d')
                     or '🏻' <= c <= '🏿'
                     or ('🇦' <= c <= '🇿' and len(parts[-1]) == 1 and '🇦' <= parts[-1] <= '🇿'))):
            parts[-1] += c
        else:
            parts.append(c)
    return parts


def width(part):
    if part == '\t':
        return 4
    if ud.category(part[0]).startswith('M') or part[0] == '\u200d':
        return 0
    return 2 if (ud.east_asian_width(part[0]) in 'WF' or '\ufe0f' in part
                 or '🇦' <= part[0] <= '🇿') else 1


def cells(text):
    if text.isascii() and '\t' not in text:
        return len(text)
    return sum(map(width, clusters(text)))


def clip(text, limit):
    result = []
    for part in clusters(text):
        limit -= width(part)
        if limit < 0:
            break
        result.append(part)
    return ''.join(result)


def wrapped(parts, limit):
    """Return screen rows and the character index for each cursor stop."""
    rows, starts = [''], [0]
    used = 0
    for index, part in enumerate(parts):
        if part == '\n':
            starts.append(index + 1)
            rows.append('')
            used = 0
            continue
        size = width(part)
        if used and used + size > limit:
            starts.append(index)
            rows.append('')
            used = 0
        rows[-1] += part if part != '\t' else ' ' * size
        used += size
    return rows, starts


def flow(line, limit):
    """Keep indentation and aligned columns intact. Drop only spaces at soft wraps."""
    row, used = '', 0
    for word in re.findall(r' *[^ ]+', clean(line).expandtabs(4).rstrip(' ')):
        size = cells(word)
        if row and used + size > limit:
            yield row
            row, used = '', 0
            word = word.lstrip(' ')
            size = cells(word)
        if size > limit:
            pieces, _ = wrapped(clusters(word), limit)
            yield from pieces[:-1]
            word = pieces[-1]
            size = cells(word)
        used += size
        row += word
    yield row


class Panel:
    def __init__(self):
        self.start = None  # Follow the newest line until the reader scrolls back.
        self.page = 0
        self.columns = None
        self.source = self.paragraphs = ()
        self.content = []
        self.offsets = [0]

    def reflow(self, lines, columns):
        """Keep only this prompt's layout, rewrapping from the first changed line."""
        lines = tuple(lines)
        if self.columns == columns and self.source == lines:
            return self.content
        paragraphs = tuple(p for line in lines for p in line.split('\n'))
        common = 0
        if self.columns == columns:
            for before, after in zip(self.paragraphs, paragraphs):
                if before != after:
                    break
                common += 1
        # A stream often appends tokens to one paragraph for many screens.
        # For plain text the previous last row is the only unsettled wrap.
        start = self.offsets[common]
        resume = 0
        if (self.columns == columns and len(self.paragraphs) == common + 1
                and len(paragraphs) > common and len(self.content) > start + 1):
            before = self.paragraphs[-1]
            if before.isascii() and before.isprintable() and paragraphs[common].startswith(before):
                start = len(self.content) - 1
                resume = len(before.rstrip(' ')) - len(self.content[-1])
        del self.content[start:]
        del self.offsets[common + 1:]
        for paragraph in paragraphs[common:]:
            self.content.extend(flow(paragraph[resume:], columns))
            resume = 0
            self.offsets.append(len(self.content))
        self.columns, self.source, self.paragraphs = columns, lines, paragraphs
        return self.content

    def rows(self, status, lines, size, height, write_mode=None):
        if size < 12 or height < 3:
            return []
        inner = size - 4
        count = min(5, max(1, height // 5), height - 2)
        content = self.reflow(lines, inner)
        last = max(0, len(content) - count)
        top = last if self.start is None else self.start
        top = max(0, min(last, top + self.page * max(1, count - 1)))
        self.start = top if top < last else None
        self.page = 0
        status = ' '.join(clean(status).split())
        label = ('GA1A  ·  ' if size >= 26 else '') + status
        badge = ''
        if write_mode is not None:
            badge = 'WRITE ENABLED' if write_mode else 'ASK TO SAVE'
            hint = r'  \write to turn ' + ('off' if write_mode else 'on')
            if len(badge + hint) > inner - 2:
                hint = r'  \write'
            label = badge + hint + '  ·  ' + status
        position = f'{top + 1}–{top + count}/{len(content)}' if last else ''
        help_text = 'PgUp/PgDn scroll   Esc cancel' if last else 'Enter send   Esc cancel'
        if len(help_text) + len(position) + 20 <= inner:
            help_text = 'Ctrl-T think   ' + help_text
        if len(help_text) + len(position) + 3 > inner:
            help_text = 'PgUp/PgDn' if last else 'Esc cancel'
        footer = (position + '   ' + help_text).strip()

        def border(left, text, right, shade):
            text = clip(text, inner - 2)
            if left == '╭' and write_mode:
                rendered = colour(text[:len(badge)], 196) + colour(text[len(badge):], shade)
            else:
                rendered = colour(text, shade)
            return (colour(left + '─ ', 69) + rendered
                    + colour(' ' + '─' * (size - 5 - cells(text)) + right, 69))

        result = [border('╭', label, '╮', 117)]
        bar = colour('│', 69)
        for i in range(top, top + count):
            row = content[i] if i < len(content) else ''
            result.append(bar + ' ' + colour(row, 117 if i == len(content) - 1 else 75)
                          + ' ' * (inner - cells(row) + 1) + bar)
        result.append(border('╰', footer, '╯', 75))
        return result


class Editor:
    def __init__(self):
        self.parts = []
        self.cursor = 0
        self.panel = Panel()
        self.goal = None
        self.layout_cache = None
        self.example = False

    @property
    def text(self):
        return ''.join(self.parts)

    def layout(self, columns):
        size = max(1, columns - 1)  # Reserve one cell against automatic margin wrap.
        prefix = '  You > ' if size >= 16 else '> ' if size >= 6 else ''
        limit = max(1, size - len(prefix))
        text = self.text
        if self.layout_cache and self.layout_cache[:2] == (limit, text):
            _, _, rows, starts = self.layout_cache
        elif text.isascii() and '\t' not in text and '\n' not in text:
            starts = list(range(0, max(1, len(text)), limit))
            rows = [text[i:i + limit] for i in starts]
        else:
            rows, starts = wrapped(self.parts, limit)
        self.layout_cache = (limit, text, rows, starts)
        y = bisect_right(starts, self.cursor) - 1
        x = sum(map(width, self.parts[starts[y]:self.cursor]))
        return prefix, rows, starts, y, x

    def frame(self, size, snapshot, highlight=None, write_mode=None):
        prefix, rows, starts, y, x = self.layout(size.columns)
        indent = ' ' * min(2, len(prefix))
        panel = self.panel.rows(*snapshot, size.columns - len(indent) - 1, size.lines - 1, write_mode)
        room = max(1, size.lines - len(panel))
        start = max(0, y - room + 1)
        view = rows[start:start + room]
        text = self.layout_cache[1]
        token = highlight(text) if highlight else ''
        first = len(text) - len(text.lstrip()) if token else 0
        for i, row in enumerate(view):
            lead = prefix if i == 0 else ' ' * len(prefix)
            if i == 0 and start and prefix:
                lead = '… '.rjust(len(prefix))
            if token:
                offset = starts[i + start] - first
                # Wrapped rows expand tabs to spaces.
                if offset < 0:
                    offset = -cells(''.join(self.parts[starts[i + start]:first]))
                row = highlight_prompt(row, token, offset)
            view[i] = colour(lead, 117) + row
        return view + [indent + row for row in panel], y - start, len(prefix) + x

    def key(self, key, preview, columns):
        if key == '\x03':
            raise KeyboardInterrupt
        if key == '\x04':
            raise EOFError
        if key == '\x07':  # Ctrl-G never replaces a user edit.
            if not self.parts or self.example:
                idea = preview.next_idea()
                if idea:
                    self.parts = clusters(idea)
                    self.cursor = len(self.parts)
                    self.example = True
                    self.panel.start = self.goal = None
                    preview.update(self.text)
            return
        if key == '\x14':  # Ctrl-T, this prompt only
            preview.cycle_thinking()
            self.panel.start = None
            return
        if key == ESC:
            preview.cancel()
            self.panel.start = None
            return
        if key in (CSI + '5~', CSI + '6~'):
            self.panel.page = -1 if key == CSI + '5~' else 1
            return
        if key in (CSI + 'A', CSI + 'B'):
            _, _, starts, y, x = self.layout(columns)
            self.goal = x if self.goal is None else self.goal
            target = y + (-1 if key.endswith('A') else 1)
            if 0 <= target < len(starts):
                cursor = starts[target]
                end = starts[target + 1] - 1 if target + 1 < len(starts) else len(self.parts)
                offset = 0
                while cursor < end and offset + width(self.parts[cursor]) <= self.goal:
                    offset += width(self.parts[cursor])
                    cursor += 1
                self.cursor = cursor
            return

        self.goal = None
        pos = self.cursor
        if key in (CSI + 'H', CSI + '1~', CSI + '7~', '\x01'):
            self.cursor = 0
            return
        elif key in (CSI + 'F', CSI + '4~', CSI + '8~', '\x05'):
            self.cursor = len(self.parts)
            return
        elif key in (CSI + 'D', '\x02'):
            self.cursor = max(0, pos - 1)
            return
        elif key in (CSI + 'C', '\x06'):
            self.cursor = min(len(self.parts), pos + 1)
            return
        elif key in ('\x7f', '\b') and pos:
            del self.parts[pos - 1]
            self.cursor -= 1
        elif key == CSI + '3~' and pos < len(self.parts):
            del self.parts[pos]
        elif key == '\x15' and pos:
            del self.parts[:pos]
            self.cursor = 0
        elif key == '\x0b' and pos < len(self.parts):
            del self.parts[pos:]
        elif key.startswith(PASTE) or not key.startswith(ESC):
            value = clean(key.removeprefix(PASTE))
            if not value:
                return
            # Reconsider the previous cluster when a combining mark arrives separately.
            start = max(0, pos - 1)
            added = clusters(''.join(self.parts[start:pos]) + value)
            self.parts[start:pos] = added
            self.cursor = start + len(added)
        else:
            return
        self.example = False
        self.panel.start = None
        preview.update(self.text)


def read_key(fd, pending):
    """Consume one complete keystroke without reading past Enter."""
    def byte():
        data = os.read(fd, 1)
        if not data:
            raise EOFError
        return data

    key = pending.pop() if pending else byte()
    if key != b'\x1b':
        while True:
            try:
                return key.decode()
            except UnicodeDecodeError as exc:
                if exc.reason != 'unexpected end of data':
                    if len(key) > 1:
                        pending.append(key[-1:])
                    return '�'
                key += byte()
    if not select.select([fd], [], [], 0.065)[0]:
        return ESC
    prefix = byte()
    if prefix not in (b'[', b'O'):
        pending.append(prefix)
        return ESC
    key = b''
    while len(key) < 32 and select.select([fd], [], [], 0.065)[0]:
        key += byte()
        if 64 <= key[-1] <= 126:
            break
    sequence = CSI + key.decode(errors='replace')
    if sequence != PASTE:
        return sequence
    # An entire paste is one edit. Embedded returns never trigger submission.
    data = bytearray()
    while not data.endswith(b'\x1b[201~'):
        next_byte = byte()
        if next_byte == b'\x03':
            raise KeyboardInterrupt
        data.extend(next_byte)
    return PASTE + data[:-6].decode(errors='replace').replace('\r\n', '\n').replace('\r', '\n')


def move_up(n):
    return '\r' + (f'{CSI}{n}A' if n else '')


class Screen:
    """Track only the rows owned by this prompt, using relative cursor movement."""
    frame = None
    size = None

    def draw(self, frame, size, *, cursor=True):
        if self.frame == frame and self.size == size:
            return
        old, previous, _ = self.frame or ([], 0, 0)
        lines, row, column = frame
        # The local terminal can shrink before SSH delivers the new size.
        # Clip that stale frame instead of wrapping borders onto extra rows
        # and leaving the relative cursor below the input on the next draw.
        output = [CSI + '?25l', CSI + '?7l']
        position = min(previous, size.lines - 1)
        if size != self.size or len(lines) < len(old):
            output.extend([move_up(position), CSI + 'J'])
            position = 0
            old = []
        for index, line in enumerate(lines):
            if index < len(old) and old[index] == line:
                continue
            # Only new rows should advance terminal scrollback.
            if index > position and index < len(old):
                output.append(f'\r{CSI}{index - position}B')
            elif index > position:
                output.append('\r\n' * (index - position))
            else:
                output.append(move_up(position - index))
            output.extend([CSI + '2K', line])
            position = index
        if row > position:
            output.append(f'\r{CSI}{row - position}B')
        else:
            output.append(move_up(position - row))
        if column:
            output.append(f'{CSI}{column}C')
        output.append(CSI + '?7h')
        if cursor:
            output.append(CSI + '?25h')
        self.frame, self.size = frame, size
        sys.stdout.write(''.join(output))
        sys.stdout.flush()

    def finish(self, submitted, highlight=None):
        output = move_up(self.frame[1] if self.frame else 0) + CSI + 'J'
        if submitted is not None:
            if highlight:
                submitted = highlight_prompt(submitted, highlight(submitted),
                                             len(submitted.lstrip()) - len(submitted))
            output += colour('  You > ', 117) + submitted.replace('\n', '\r\n') + '\r\n'
        sys.stdout.write(CSI + '?7h' + output + CSI + '0m' + CSI + '?2004l' + CSI + '?25h')
        sys.stdout.flush()


def read_prompt(preview, *, highlight=None):
    """Return an edited prompt. The caller owns the preview after submission."""
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    screen, editor = Screen(), Editor()
    submitted = None
    try:
        tty.setraw(fd, termios.TCSANOW)
        sys.stdout.write('\r\n' + CSI + '?2004h')
        pending = []
        changed = True
        last = None
        while True:
            size = os.get_terminal_size(fd)
            if not size.columns or not size.lines:
                size = os.terminal_size((80, 24))
            status, lines = preview.snapshot()
            snapshot = (status, tuple(lines))
            if changed or size != screen.size or snapshot != last:
                screen.draw(editor.frame(size, snapshot, highlight, getattr(preview, 'write_mode', None)), size)
                changed, last = False, snapshot
            if pending or select.select([fd], [], [], 0.032)[0]:
                key = read_key(fd, pending)
                if key in RETURN:
                    submitted = editor.text
                    return submitted
                editor.key(key, preview, size.columns)
                changed = True
    finally:
        try:
            if submitted is None:
                preview.cancel()
        finally:
            try:
                screen.finish(submitted, highlight)
            finally:
                termios.tcsetattr(fd, termios.TCSANOW, saved)
