"""Exercise the inline terminal against disposable PTYs with synthetic input only."""
import fcntl
from io import StringIO
import json
import os
from pathlib import Path
import pty
import select
import struct
import subprocess
import sys
import termios
import time
import unittest
from unittest.mock import Mock, patch

from ga1a_os import composer as c
from ga1a_os import harness


class Editing(unittest.TestCase):
    def setUp(self):
        self.editor = c.Editor()
        self.preview = Mock()

    def type(self, *keys):
        for key in keys:
            self.editor.key(key, self.preview, 24)

    def test_write_badge(self):
        with patch.dict(os.environ):
            os.environ.pop('NO_COLOR', None)
            panel = self.editor.panel
            row = panel.rows('ISTA', [], 80, 20, True)[0]
            self.assertIn('\x1b[38;5;196mWRITE ENABLED\x1b[0m', row)
            self.assertIn(r'\write to turn off', row)
            self.assertIn(r'\write to turn on', panel.rows('ISTA', [], 80, 20, False)[0])
            self.assertNotIn('WRITE ENABLED', panel.rows('ISTA', [], 80, 20)[0])
            os.environ['NO_COLOR'] = '1'
            for width in (12, 24, 32, 48, 80):
                self.assertEqual(c.cells(panel.rows('ISTA', [], width, 20, True)[0]), width)

    def test_one_yellow_prompt_without_cursor_drift(self):
        with patch.dict(os.environ):
            os.environ.pop('NO_COLOR',None)
            self.type(c.PASTE + '/math 2+2 /code')
            render = self.editor.frame
            size = os.terminal_size((80,24))
            line = render(size, ('Live', []), harness.command)[0][0]
            self.assertIn('\x1b[38;5;220m/math\x1b[0m 2+2 /code', line)
            for cols in (7, 17, 80):
                size = os.terminal_size((cols,24))
                plain = render(size, ('Live', []))
                marked = render(size, ('Live', []), harness.command)
                self.assertEqual(plain[1:],marked[1:])
                os.environ['NO_COLOR'] = '1'
                self.assertEqual(render(size, ('Live', []), harness.command),render(size, ('Live', [])))
                del os.environ['NO_COLOR']
            for text in ('/mathx question', '/save', 'try /math 1', '/unknown', '/live fast'):
                self.assertFalse(harness.command(text))

    def test_examples_never_replace_edits_or_run_from_paste(self):
        self.preview.next_idea.side_effect = ['one', 'two', 'three']
        self.type('\x07', '\x07')
        self.assertEqual(self.editor.text, 'two')
        self.type('!', '\x07', c.PASTE+'\x07')
        self.assertEqual(self.editor.text, 'two!')
        self.assertEqual(self.preview.next_idea.call_count, 2)
        self.type('\x15', '\x07')
        self.assertEqual(self.editor.text, 'three')
        self.preview.update.assert_called_with('three')

    def test_mac_hint_survives_narrow_windows(self):
        from ga1a_os.typing_preview import Preview
        preview = Preview(None, [], direct=True)
        self.addCleanup(preview.close)
        with patch.dict(os.environ, NO_COLOR='1'):
            for cols in (32, 48, 80, 131):
                frame, _, _ = self.editor.frame(os.terminal_size((cols, 24)), preview.snapshot())
                self.assertIn('Ctrl-G (Fn+Ctrl-G on Mac)', '\n'.join(frame))
                self.assertTrue(all(c.cells(line) < cols for line in frame))

    def test_thinking_shortcut_preserves_cursor_and_draft(self):
        self.type('light blue balloon', c.CSI+'D')
        before = (self.editor.cursor, self.editor.text)
        self.type('\x14')
        self.preview.cycle_thinking.assert_called_once_with()
        self.assertEqual((self.editor.cursor, self.editor.text), before)
        self.type(c.PASTE+'a\x14b')
        self.preview.cycle_thinking.assert_called_once_with()
        self.assertNotIn('\x14', self.editor.text)

    def test_edit_graphemes_and_move_without_resending(self):
        self.type('e', '\u0301', '文', '👩', '\u200d', '💻', '🇦', '🇺')
        self.assertEqual(self.editor.parts, ['é', '文', '👩‍💻', '🇦🇺'])
        self.assertEqual(c.cells(self.editor.text), 7)
        self.type(c.CSI + 'H', c.CSI + 'C', c.CSI + '3~', c.CSI + 'F', '\x7f')
        self.assertEqual(self.editor.text, 'é👩‍💻')
        self.preview.update.assert_called_with('é👩‍💻')
        self.assertEqual(self.preview.update.call_count, 10)
        self.type(c.ESC)
        self.preview.cancel.assert_called_once()
        self.assertEqual(self.editor.text, 'é👩‍💻')

    @patch.dict(os.environ, {'NO_COLOR': '1'})
    def test_resize_wrap_cursor_and_vertical_navigation(self):
        self.type('123456789012345678901234567890123456')
        size = os.terminal_size((24, 10))
        frame, y, x = self.editor.frame(size, ('Typing', []))
        self.assertEqual((y, x), (2, 14))
        self.assertTrue(frame[0].startswith('  You > '))
        self.assertIn('╭', frame[3])
        self.type(c.CSI + 'A', c.CSI + 'A')
        self.assertEqual(self.editor.cursor, 6)
        self.type(c.CSI + 'B')
        self.assertEqual(self.editor.cursor, 21)
        self.type('文' * 100)
        for columns, rows in ((80, 24), (24, 10), (17, 5), (10, 2), (8, 1)):
            frame, y, x = self.editor.frame(os.terminal_size((columns, rows)), ('Typing', ['🌊' * 40]))
            self.assertLessEqual(len(frame), rows)
            self.assertTrue(all(c.cells(line) < columns for line in frame))
            self.assertTrue(0 <= y < rows and 0 <= x < columns)

    @patch.dict(os.environ, {'NO_COLOR': '1'})
    def test_pages_stay_anchored_while_streaming_and_rejoin_tail(self):
        lines = [f'line {x}' for x in range(10)]
        def page():
            frame, _, _ = self.editor.frame(os.terminal_size((60, 21)), ('Preview', lines))
            return '\n'.join(frame)
        self.assertIn('line 9', page())
        self.type(c.CSI + '5~')
        self.assertIn('line 3', page())
        lines.append('newest')
        self.assertNotIn('newest', page())
        self.assertIn('line 3', page())
        for _ in range(2):
            self.type(c.CSI + '6~')
            page()
        self.assertIn('newest', page())
        lines.append('later')
        self.assertIn('later', page())
        self.preview.update.assert_not_called()

    @patch.dict(os.environ, {'NO_COLOR': '1'})
    def test_neutralize_terminal_controls_in_all_untrusted_text(self):
        unsafe = '\x1b]52;c;fake\x07\x9b3J\r\u202e'
        self.type(c.PASTE + unsafe)
        size = os.terminal_size((72, 24))
        frame, _, _ = self.editor.frame(size, (unsafe, [unsafe]))
        for char in '\x1b\x07\x9b\r\u202e':
            self.assertNotIn(char, ''.join(frame) + self.editor.text)
        self.assertIn('fake', self.editor.text)

    def test_code_indentation_wrap_and_streamed_tail(self):
        panel = self.editor.panel
        code = 'def answer():\n\treturn  42\n\n'
        self.assertEqual(panel.reflow([code], 18), ['def answer():', '    return  42', '', ''])
        body = 'a long reply ' * 100
        panel.reflow([code + body], 18)
        with patch.object(c, 'flow', wraps=c.flow) as wrap:
            self.type('x')
            panel.reflow([code + body], 18)
            wrap.assert_not_called()
            body += 'more'
            panel.reflow([code + body], 18)
            self.assertLess(len(wrap.call_args.args[0]), 30)
        for suffix in (' text', '      ', 'longword' * 4, ' 中文🌊', '\x1b[2J', '\n    done'):
            body += suffix
            self.assertEqual(panel.reflow([code + body], 18), c.Panel().reflow([code + body], 18))
        self.assertEqual(panel.reflow(['other'], 18), ['other'])
        self.assertEqual(panel.reflow(['other'], 3), ['oth', 'er'])
        self.assertEqual(panel.reflow([], 3), [])

    def test_stale_width_frame_cannot_wrap_during_ssh_resize(self):
        screen = c.Screen()
        self.type('1+1+1*2')
        for cols in (145, 131, 72, 131):
            size = os.terminal_size((cols, 37))
            with patch.object(sys, 'stdout', StringIO()) as out:
                screen.draw(self.editor.frame(size, ('Exact calculation', ['4'])), size)
                raw = out.getvalue()
            self.assertLess(raw.index(c.CSI + '?7l'), raw.index('You >'))
            self.assertLess(raw.index('╯'), raw.index(c.CSI + '?7h'))
            self.assertEqual(raw.count('You >'), 1)
            self.assertIn(c.CSI + 'J', raw)
            self.assertNotIn(c.CSI + '2J', raw)

    def test_only_changed_rows_travel_over_ssh(self):
        size = os.terminal_size((72, 24))
        screen = c.Screen()
        def draw(text):
            with patch.object(sys, 'stdout', StringIO()) as out:
                screen.draw(self.editor.frame(size, ('Live', ['stable', text])), size)
                return out.getvalue()
        self.assertIn('stable', draw('early'))
        delta = draw('later')
        self.assertIn('later', delta)
        self.assertNotIn('stable', delta)
        self.assertNotIn('You >', delta)
        self.assertNotIn('\n', delta)
        self.assertEqual(draw('later'), '')


CLIENT = '''
from ga1a_os.composer import read_prompt
import json, sys
events = []
class Preview:
    def snapshot(self):
        return 'Live', ['listening' if not events else 'updated']
    def update(self, text):
        events.append(text)
    def cancel(self):
        events.append(None)
try:
    value = read_prompt(Preview())
except (KeyboardInterrupt, EOFError) as exc:
    value = type(exc).__name__
print(json.dumps([value, events]), file=sys.stderr)
'''


class Terminal(unittest.TestCase):
    def resize(self, rows, columns):
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack('HHHH', rows, columns, 0, 0))

    def read_until(self, token):
        result = bytearray()
        deadline = time.monotonic() + 5
        while token not in result:
            timeout = max(0, deadline - time.monotonic())
            if not select.select([self.master], [], [], timeout)[0]:
                self.fail(f'Missing terminal output {token!r}')
            result.extend(os.read(self.master, 65536))
        return result

    def run_client(self, keys, resize=False):
        self.master, self.slave = pty.openpty()
        self.addCleanup(os.close, self.master)
        self.addCleanup(os.close, self.slave)
        self.resize(24, 80)
        saved = termios.tcgetattr(self.slave)
        with subprocess.Popen([sys.executable, '-B', '-c', CLIENT],
                              cwd=Path(__file__).resolve().parents[1],
                              stdin=self.slave, stdout=self.slave, stderr=subprocess.PIPE,
                              env=dict(os.environ, PYTHONUTF8='1')) as proc:
            try:
                output = self.read_until(b'listening')
                if resize:
                    self.resize(12, 40)
                    output += self.read_until(b'listening')
                os.write(self.master, keys)
                output += self.read_until(b'\x1b[?2004l')
                _, response = proc.communicate(timeout=5)
            finally:
                if proc.poll() is None:
                    proc.kill()
        self.assertEqual(proc.returncode, 0, response)
        restored = termios.tcgetattr(self.slave)
        if sys.platform == 'darwin':
            # Darwin sets PENDIN itself when canonical input is re-enabled.
            restored[3] &= ~termios.PENDIN
            saved[3] &= ~termios.PENDIN
        self.assertEqual(restored, saved)
        self.assertIn(b'\x1b[?2004h', output)
        self.assertIn(b'\x1b[?25h', output)
        self.assertNotIn(b'\x1b[2J', output)
        self.assertNotIn(b'\x1b[?1049h', output)
        return json.loads(response)

    def test_paste_multiline_update_once_resize_and_submit(self):
        keys = (c.PASTE + '日本\r\nblue\tsea' + c.CSI + '201~\r').encode()
        text = '日本\nblue\tsea'
        self.assertEqual(self.run_client(keys, resize=True), [text, [text]])

    def test_complete_escape_sequences_and_cancel_before_enter(self):
        result = self.run_client(b'ab\x1b[D!\x1b[3~\x1bOH?\x1bOF\x1b\r')
        self.assertEqual(result, ['?a!', ['a', 'ab', 'a!b', 'a!', '?a!', None]])

    def test_interrupts_always_cancel_and_restore_tty(self):
        for key, result in [(b'\x03', 'KeyboardInterrupt'), (b'\x04', 'EOFError')]:
            self.assertEqual(self.run_client(b'x' + key), [result, ['x', None]])


if __name__ == '__main__':
    unittest.main()
