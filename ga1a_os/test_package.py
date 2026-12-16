"""Exercise the installer offline in a private directory outside Git."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from ga1a_os import package


class PackageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / 'app'
        self.current = self.root / 'current'
        self.old = self.fixture('1.4.0')
        self.new = self.fixture('1.4.1')

    def fixture(self, version):
        output = self.base / (version + '.pyz')
        files = {'ga1a_os/headless.py': version.encode(), 'engine/serve': b'dummy'}
        with patch.object(package, 'contents', return_value=files):
            package.build(output, version)
        return output

    def test_install_upgrade_rollback_uninstall(self):
        package.manage(self.old, 'install', self.root)
        package.manage(self.old, 'install', self.root)
        package.manage(self.new, 'install', self.root)
        self.assertEqual(self.current.resolve().name, '1.4.1')
        with self.assertRaisesRegex(ValueError, 'not current'):
            package.manage(self.old, 'verify', self.root)
        package.manage(self.old, 'rollback', self.root)
        package.manage(self.new, 'uninstall', self.root)
        self.assertEqual(package.manage(self.old, 'verify', self.root), '1.4.0')
        package.manage(self.old, 'uninstall', self.root)
        self.assertFalse(self.current.is_symlink())
        self.assertEqual(list((self.root / 'releases').iterdir()), [])

    def test_interruption_before_switch(self):
        package.manage(self.old, 'install', self.root)
        # Exit without running Python cleanups, during staging and after publication.
        code = """import os, sys
from pathlib import Path
from ga1a_os import package
setattr(os, sys.argv[1], lambda *args: os._exit(42))
package.manage(Path(sys.argv[2]), 'install', Path(sys.argv[3]))
"""
        for call in ('fchmod', 'replace'):
            result = subprocess.run([sys.executable, '-B', '-c', code, call, self.new, self.root],
                                    cwd=Path(__file__).resolve().parents[1], timeout=10)
            self.assertEqual(result.returncode, 42)
            package.manage(self.old, 'verify', self.root)
        package.manage(self.new, 'install', self.root)
        package.manage(self.new, 'verify', self.root)

    def test_corrupt_payload_cannot_replace_active_release(self):
        package.manage(self.old, 'install', self.root)
        broken = self.base / 'damaged.pyz'
        with zipfile.ZipFile(self.new) as src, zipfile.ZipFile(broken, 'w') as dst:
            for name in src.namelist():
                dst.writestr(name, b'changed' if name == 'payload/engine/serve' else src.read(name))
        with self.assertRaisesRegex(ValueError, 'Invalid payload'):
            package.manage(broken, 'install', self.root)
        package.manage(self.old, 'verify', self.root)

    def test_unsafe_archive_and_foreign_directory(self):
        with self.assertRaises(ValueError):
            self.fixture('..')
        files = {'ga1a_os/headless.py': b'', '../outside': b'unexpected'}
        bad = self.base / 'bad.pyz'
        with patch.object(package, 'contents', return_value=files):
            package.build(bad, '1.0.0')
        with self.assertRaisesRegex(ValueError, 'Invalid payload name'):
            package.manage(bad, 'install', self.root)
        self.assertFalse(self.root.exists())
        self.root.mkdir(mode=0o700)
        (self.root / 'personal').touch()
        with self.assertRaisesRegex(ValueError, 'empty package root'):
            package.manage(self.old, 'install', self.root)
        self.assertEqual([p.name for p in self.root.iterdir()], ['personal'])

    def test_keep_user_files_and_reject_links(self):
        package.manage(self.old, 'install', self.root)
        item = self.current / 'engine/serve'
        extra = self.current / 'unrelated'
        extra.write_bytes(b'keep')
        with self.assertRaises(ValueError):
            package.manage(self.old, 'uninstall', self.root)
        self.assertEqual(extra.read_bytes(), b'keep')
        extra.unlink()
        item.write_bytes(b'edited')
        package.manage(self.new, 'install', self.root)
        with self.assertRaisesRegex(ValueError, 'Changed file'):
            package.manage(self.old, 'rollback', self.root)
        self.assertEqual(self.current.resolve().name, '1.4.1')
        item.unlink()
        item.symlink_to(self.old)
        with self.assertRaises(ValueError):
            package.manage(self.new, 'uninstall', self.root)
        self.assertTrue(self.old.is_file())

    def test_build_destination_and_owner_directory(self):
        with self.assertRaises(FileExistsError):
            self.fixture('1.4.0')
        self.root.mkdir()
        self.root.chmod(0o755)
        with self.assertRaises(ValueError):
            package.manage(self.old, 'install', self.root)
        self.root.rmdir()
        self.root.symlink_to(self.base)
        with self.assertRaises(ValueError):
            package.manage(self.old, 'install', self.root)

    def test_real_zipapp_outside_checkout(self):
        bundle = self.base / 'ga1a.pyz'
        package.build(bundle, '1.4.0')
        version, manifest, files = package.read_package(bundle)
        self.assertEqual(version, '1.4.0')
        self.assertEqual(len(files['ga1a_os/required.sha256'].splitlines()), 18)
        self.assertEqual(len(files['ga1a_os/runtime.sha256'].splitlines()), 25)
        self.assertEqual(files['engine/profile'], files['engine/profile.boost72'])
        self.assertFalse(any(name.endswith('.gguf') or name.startswith('results/') for name in manifest))
        env = {'HOME': str(self.base), 'PATH': os.defpath, 'PYTHONNOUSERSITE': '1'}

        def run(folder, *args):
            result = subprocess.run([sys.executable, '-B', *args], cwd=folder, env=env,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)

        run(self.base, bundle, 'install')
        folder = self.base / '.local/share/ga1a-os/current'
        run(folder, '-Es', '-c', 'from ga1a_os import engine, headless; '
            'engine.entries(); headless.gateway_modules()')
        for name in ('ga1a_worker', 'ga1a_os.headless', 'ga1a_os.manager'):
            run(folder, '-m', name, '--help')
        run(folder, 'chat/lan.py', '--help')
        run(self.base, bundle, 'verify')
