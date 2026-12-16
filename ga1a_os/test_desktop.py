"""Only synthetic pages, temporary Desktops and local pipes."""
from contextlib import redirect_stdout
from datetime import datetime
from io import BytesIO, StringIO
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from ga1a_os import terminal


class Desktop(unittest.TestCase):
    tag = '7' * 32
    page = '<!doctype html>\n<html><title>../Do not use as a name ☀</title></html>\n'

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        launcher = Path(__file__).resolve().parents[1] / 'GA1A.command'
        app = runpy.run_path(str(launcher))
        self.desktop = app['desktop']
        self.relay = app['relay']
        clock = Mock()
        clock.now.return_value = datetime(2026, 1, 2, 3, 4, 5)
        mock = patch.dict(self.relay.__globals__, desktop=lambda: self.folder, datetime=clock)
        mock.start()
        self.addCleanup(mock.stop)

    def transfer(self, data, size=32768):
        class Reader(BytesIO):
            def read1(self, count):
                return self.read(min(count, size))
        out = BytesIO()
        self.relay(Reader(data), out, self.tag)
        return out.getvalue().decode()

    def frame(self, text=None):
        with redirect_stdout(StringIO()) as out:
            terminal.save_page(text or self.page, self.tag)
        return out.getvalue().replace('\n', '\r\n').encode()

    def test_fragmented_terminal_output_and_repeat(self):
        frame = self.frame()
        output = self.transfer('Before ☀'.encode() + frame + frame + b'After', 1)
        self.assertTrue(output.startswith('Before ☀  Saved to '))
        self.assertTrue(output.endswith('After'))
        self.assertNotIn(self.tag, output)
        files = list(self.folder.iterdir())
        self.assertEqual(len(files), 2)
        for file in files:
            self.assertTrue(file.name.startswith('GA1A Page '))
            self.assertEqual(file.suffix, '.html')
            self.assertIn(str(file), output)
            self.assertEqual(file.read_bytes(), self.page.encode())
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)

    def test_no_transfer_on_invalid_or_incomplete_data(self):
        frame = self.frame()
        for data in (frame[:-2], frame.replace(self.tag.encode(), b'wrong'), frame[:-6]+b'!!!\n',
                     self.page.encode(), terminal.visible(frame.decode()).encode()):
            self.assertNotIn('Saved to ', self.transfer(data))
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_missing_desktop(self):
        self.folder.rmdir()
        self.assertIn('Save failed', self.transfer(self.frame()))
        self.assertFalse(self.folder.exists())

    def test_windows_asks_for_redirected_desktop(self):
        import ctypes
        import uuid
        api = Mock()
        name = 'D:/OneDrive/Documents/Bureau'
        def locate(guid, flags, token, location):
            self.assertEqual(bytes(guid._obj),
                             uuid.UUID('B4BFCC3A-DB2C-424C-B029-7FE99A87C641').bytes_le)
            location._obj.value = name
            return 0
        api.shell32.SHGetKnownFolderPath.side_effect = locate
        with patch.object(sys, 'platform', 'win32'), patch.object(ctypes, 'windll', api, create=True):
            self.assertEqual(self.desktop(), Path(name))
            api.ole32.CoTaskMemFree.assert_called_once()
            api.shell32.SHGetKnownFolderPath.side_effect = None
            api.shell32.SHGetKnownFolderPath.return_value = 1
            with self.assertRaises(OSError):
                self.desktop()

    def test_large_answer(self):
        data = '<html>' + '🟦' * 25000 + '</html>\n'
        self.assertIn('Saved to ', self.transfer(self.frame(data), 73))
        self.assertEqual(next(self.folder.iterdir()).read_text(), data)

    def test_desktop_hint_then_save_only_on_request(self):
        def reply(info, history, prompt, **kwargs):
            history.append(dict(role='assistant', content=self.page))
        out = StringIO()
        out.isatty = lambda: True
        with patch.dict(os.environ, TERM='dumb'), redirect_stdout(out), \
                patch.object(terminal.sys.stdin, 'isatty', return_value=True), \
                patch.object(terminal, 'status'), patch.object(terminal, 'welcome'), \
                patch('ga1a_os.updates.Notices'), patch.object(terminal, 'answer', side_effect=reply), \
                patch('builtins.input', side_effect=['/help','page','/save','/new','/save','/exit']):
            terminal.main(Mock(), desktop=self.tag)
        self.assertIn('Type /save to save this page to your Desktop.', out.getvalue())
        self.assertNotIn('scp ', out.getvalue())
        self.assertEqual(out.getvalue().count(self.tag), 1)
        self.assertEqual(self.transfer(out.getvalue().encode()).count('Saved to '), 1)
