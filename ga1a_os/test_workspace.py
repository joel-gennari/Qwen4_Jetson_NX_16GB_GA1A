"""Current-folder file operations against temporary projects only."""
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from ga1a_os import workspace as local


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.root = self.home / 'work'
        self.root.mkdir()
        env = patch.dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.ws = local.Workspace(self.root)

    def write(self, name, data=b'example'):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_search_and_paths(self):
        self.write('AGENTS.md', b'Test first.')
        self.write('docs/agents.md', b'Other instructions.')
        self.write('src/reset.js', b'const resetPageStyle = 1')
        self.write('src/view/CartPanel.tsx', b'// page\nexport function resetPage() {}')
        self.write('src/styles/mobile.css', b'@media screen {\n  .cart-reset {display:none}\n}')
        self.assertEqual(self.ws.search('open AGENTS.md')[0][0].name, 'AGENTS.md')
        self.assertEqual(self.ws.search('docs/agents.md')[0][0].name, 'docs/agents.md')
        top, line = self.ws.search('find resetPage', 1)[0]
        self.assertEqual((top.name, line), ('src/view/CartPanel.tsx', 2))
        self.assertEqual(self.ws.search('cart-reset')[0][1], 2)
        self.assertEqual(self.ws.search('unknown_word'), [])

    def test_exclusions_for_listing_and_direct_read(self):
        self.write('.gitignore', b'/tmp/\nsrc/**/cache*.js\n*.sample.md\n')
        self.write('src/.gitignore', b'notes/\n')
        self.write('addon/.git', b'gitdir: example\n')
        self.write('src/AGENTS.md')
        self.write('src/tmp/note.md')
        denied = ['.env', '.hidden/page.txt', 'passwords.txt', 'api_key.json', 'private/data.csv',
                  'credentials.yaml', 'secrets.json', 'key.pem', 'node_modules/a.js', 'dist/app.js',
                  'tmp/data.md', 'addon/src/index.js', 'src/notes/one.md', 'two.sample.md',
                  'src/cacheA.js', 'src/nested/cacheB.js', 'too_big.md']
        for name in denied:
            self.write(name, b'x' * (local.MAX_FILE+1) if name == 'too_big.md' else b'x')
        self.assertEqual(self.ws.files(), ['src/AGENTS.md', 'src/tmp/note.md'])
        for path in denied:
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.ws.read(path)

    def test_untrusted_names(self):
        for name in ('', '../other.txt', '/file.md', 'a/../../out.py', './app.js',
                     r'\\host\share\test.md', 'C:/test.md', 'NUL.md', 'COM1.py', 'aux .md',
                     'LPT¹.js', 'test.md:stream.py', 'name./a.txt', 'a//b.txt', 'b\n.md'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.ws.read(name)
        with self.assertRaises(ValueError):
            local.Workspace(self.home)
        with self.assertRaises(ValueError):
            local.Workspace(self.home.parent)

    def test_limits_and_binary(self):
        for i, data in enumerate((b'\x00', b'\x1b[0m', b'\xff', b'\xc2\x9b')):
            name = f'{i}.md'
            self.write(name, data)
            with self.assertRaises(ValueError):
                self.ws.read(name)
        with patch.object(local, 'MAX_FILES', 2):
            self.assertEqual(len(self.ws.files()), 2)
            self.assertTrue(self.ws.truncated)
        self.write('hello.txt', b'a phrase')
        self.write('later.txt', b'another phrase')
        with patch.object(local, 'MAX_SEARCH', 3):
            self.ws.search('phrase')
            self.assertTrue(self.ws.truncated)

    def test_approval_backup_and_format(self):
        source = b'\xef\xbb\xbfTitle\r\nText\r\n\r\n'
        path = self.write('notes/AGENTS.md', source)
        path.chmod(0o740)
        before = self.ws.read('notes/AGENTS.md')
        self.assertEqual(before.text, 'Title\nText\n\n')
        with self.assertRaises(ValueError):
            self.ws.apply(before, 'new', approved=False)
        self.assertFalse((self.home/'.local').exists())
        revised = self.ws.normalized(before, 'Proposal\r\nReady')
        self.assertEqual(revised, 'Proposal\nReady\n\n')
        backup = self.ws.apply(before, revised, approved=True)
        self.assertFalse(backup.is_relative_to(self.root))
        self.assertEqual(backup.read_bytes(), source)
        self.assertEqual(path.read_bytes(), b'\xef\xbb\xbfProposal\r\nReady\r\n\r\n')
        if os.name == 'posix':
            self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(backup.parent.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o740)
        with self.assertRaises(ValueError):
            self.ws.apply(before, 'again', approved=True)
        self.assertEqual(self.ws.files(), ['notes/AGENTS.md'])

    def test_no_end_and_invalid_changes(self):
        name = 'notes.txt'
        path = self.write(name, b'first')
        item = self.ws.read(name)
        for new in ('', ' ', 'first\n', 'bad\x00', 'x'*(local.MAX_FILE+1)):
            with self.assertRaises(ValueError):
                self.ws.apply(item, new, approved=True)
        self.ws.apply(item, 'second\n', approved=True)
        self.assertEqual(path.read_bytes(), b'second')
        path.write_bytes(b'first\nsecond\r\n')
        with self.assertRaises(ValueError):
            self.ws.apply(self.ws.read(name), 'test', approved=True)

    def test_changed_during_review(self):
        path = self.write('index.html')
        item = self.ws.read('index.html')
        path.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.ws.check(item)
        fresh = self.ws.read('index.html')
        self.write('.gitignore', b'index.html')
        with self.assertRaises(ValueError):
            self.ws.apply(fresh, 'replacement', approved=True)
        self.assertEqual(path.read_bytes(), b'changed')

    def test_changed_while_saving(self):
        path = self.write('index.html')
        item = self.ws.read('index.html')
        backup = self.ws._backup

        def interfere(data):
            path.write_bytes(b'newer')
            return backup(data)

        with patch.object(self.ws, '_backup', interfere), self.assertRaises(ValueError):
            self.ws.apply(item, 'replacement', approved=True)
        self.assertEqual(path.read_bytes(), b'newer')
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_interrupted_replace(self):
        path = self.write('index.html')
        with patch.object(os, 'replace', side_effect=OSError), self.assertRaises(OSError):
            self.ws.apply(self.ws.read('index.html'), 'new', approved=True)
        self.assertEqual(path.read_bytes(), b'example')
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_root_replacement_and_different_checkout(self):
        self.write('AGENTS.md')
        snapshot = self.ws.read('AGENTS.md')
        self.root.rename(self.home/'old')
        self.write('AGENTS.md')
        with self.assertRaises(ValueError):
            self.ws.files()
        with self.assertRaises(ValueError):
            local.Workspace(self.root).apply(snapshot, 'new', approved=True)

    @unittest.skipUnless(os.name == 'posix', 'POSIX file checks')
    def test_links_and_special_files(self):
        path = self.write('entry.md')
        (self.root/'linked.md').symlink_to(path)
        (self.root/'outside').symlink_to(self.home, target_is_directory=True)
        os.link(path, self.root/'hard.md')
        os.mkfifo(self.root/'pipe.txt')
        self.assertEqual(self.ws.files(), [])
        for name in ('entry.md', 'linked.md', 'hard.md', 'outside/work/entry.md', 'pipe.txt'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.ws.read(name)
        target = self.write('safe.md')
        (self.home/'.local').symlink_to(self.root)
        with self.assertRaises(ValueError):
            self.ws.apply(self.ws.read('safe.md'), 'new', approved=True)
        self.assertEqual(target.read_bytes(), b'example')

    def test_reparse(self):
        info = type('Entry', (), dict(st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT))
        self.assertTrue(local._link(info))
