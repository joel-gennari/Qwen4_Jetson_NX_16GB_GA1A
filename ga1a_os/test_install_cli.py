"""Exercise the fresh-install command using synthetic runtimes and temporary homes."""
from hashlib import sha256
from importlib.machinery import SourceFileLoader
import os
from pathlib import Path
import sys
import tempfile
from types import ModuleType
import unittest
from unittest.mock import patch

from ga1a_os import engine, image, package


COMMAND = Path(__file__).resolve().parents[1] / 'install-ga1a'
cli = ModuleType('install_ga1a')
cli.__file__ = str(COMMAND)
with patch.object(sys, 'path', sys.path.copy()):
    SourceFileLoader(cli.__name__, str(COMMAND)).exec_module(cli)
CHECK_OWNER = cli.require_owner


class InstallTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.home = Path(work.name).resolve()
        self.runtime = self.home / 'qwen4'
        (self.runtime / 'runs').mkdir(mode=0o700, parents=True)
        self.runtime.chmod(0o700)
        self.root = self.home / '.local/share/ga1a-os'
        self.launcher = self.home / '.local/bin/ga1a'
        self.units = self.home / '.config/systemd/user'
        self.marker = self.home / '.config/ga1a/keep-loaded'
        self.payload = {f'ga1a_os/{name}.py': b'' for name in
                        ('__init__', 'terminal', 'composer', 'typing_preview', 'running_sum', 'live')}
        self.payload['ga1a_os/headless.py'] = b'def gateway_modules(): pass\n'
        self.payload['ga1a_os/runtime.sha256'] = b'pinned inventory'
        self.owner = self.replace(cli, 'require_owner')
        self.target = self.replace(image, 'check_target')
        self.replace(cli.shutil, 'which', return_value='/usr/bin/fixture')
        self.verify = self.replace(engine, 'verify')
        self.replace(engine, 'inventory', return_value=b'pinned inventory')
        self.replace(package, 'contents', return_value=self.payload)
        # The import probe must only see the temporary owner's home.
        env = patch.dict(os.environ, {'HOME': str(self.home)})
        env.start()
        self.addCleanup(env.stop)

    def replace(self, module, name, **kwargs):
        context = patch.object(module, name, **kwargs)
        self.addCleanup(context.stop)
        return context.start()

    def test_check_verifies_without_installing(self):
        self.assertIsNone(cli.install(self.home, check=True))
        self.verify.assert_called_once_with(self.runtime, weights=True)
        self.assertFalse((self.home/'.local').exists())
        self.assertFalse((self.home/'.config').exists())

    def test_default_install_and_refusal_to_upgrade(self):
        digest = cli.install(self.home)
        self.owner.assert_called_once()
        self.target.assert_called_once()
        self.verify.assert_called_once_with(self.runtime, weights=True)
        archive = self.root / 'ga1a-1.13.1.pyz'
        self.assertEqual(digest, sha256(archive.read_bytes()).hexdigest())
        self.assertEqual(package.manage(archive, 'verify', self.root), '1.13.1')
        self.assertEqual(self.launcher.stat().st_mode & 0o777, 0o700)
        self.assertIn('exec /usr/bin/python3 -EsB -m ga1a_os.terminal', self.launcher.read_text())
        self.assertEqual(set(p.name for p in self.units.iterdir()), set(cli.UNITS))
        for name in cli.UNITS:
            self.assertEqual((self.units / name).read_bytes(), Path(__file__).with_name(name).read_bytes())
        self.assertFalse(self.marker.exists())
        with self.assertRaisesRegex(ValueError, 'Fresh installs'):
            cli.install(self.home, keep_loaded=True)
        self.assertFalse(self.marker.exists())
        self.assertEqual(package.manage(archive, 'verify', self.root), '1.13.1')

    def test_never_root_or_linked_lock(self):
        with patch('os.geteuid', return_value=0), self.assertRaisesRegex(ValueError, 'without sudo'):
            CHECK_OWNER()
        lock = self.runtime / 'runs/lock'
        lock.symlink_to('missing')
        with self.assertRaisesRegex(ValueError, 'runs/lock'):
            cli.install(self.home)
        self.verify.assert_not_called()
        self.assertTrue(lock.is_symlink())

    def test_explicit_options(self):
        with patch.object(sys, 'argv', [str(COMMAND), '--keep-loaded', '--no-units']), \
                patch('builtins.print'):
            previous = os.umask(0o077)
            try:
                cli.main()
            finally:
                os.umask(previous)
        self.assertTrue(self.launcher.is_file())
        self.assertFalse(self.units.exists())
        self.assertEqual(self.marker.read_bytes(), b'')
        self.assertEqual(self.marker.stat().st_mode & 0o777, 0o600)

    def test_reject_old_pilot_config_and_dangling_links(self):
        for path in (self.root, self.launcher, self.marker, self.units / cli.UNITS[0],
                     self.home / '.local/state/ga1a'):
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            path.write_text('keep')
            with self.assertRaises(ValueError):
                cli.install(self.home)
            self.assertEqual(path.read_text(), 'keep')
            path.unlink()
        self.launcher.symlink_to('missing')
        with self.assertRaises(ValueError):
            cli.install(self.home)
        self.assertTrue(self.launcher.is_symlink())
        self.verify.assert_not_called()

    def test_refuse_linked_or_shared_directories(self):
        base = self.home / '.local'
        base.symlink_to(self.runtime)
        with self.assertRaises(ValueError):
            cli.install(self.home)
        base.unlink()
        base.mkdir()
        base.chmod(0o777)
        with self.assertRaises(ValueError):
            cli.install(self.home)
        self.assertFalse(self.root.exists())
        self.verify.assert_not_called()

    def test_unsupported_target_or_failed_hash_leaves_no_install(self):
        self.target.side_effect = ValueError('unsupported board')
        with self.assertRaisesRegex(ValueError, 'unsupported board'):
            cli.install(self.home)
        self.verify.assert_not_called()
        self.target.side_effect = None
        self.verify.side_effect = ValueError('engine hash mismatch')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            cli.install(self.home)
        self.assertEqual(list(self.home.iterdir()), [self.runtime])

    def test_incompatible_package_stays_unpublished(self):
        self.payload['ga1a_os/runtime.sha256'] = b'other inventory'
        with self.assertRaisesRegex(ValueError, 'inventories differ'):
            cli.install(self.home)
        self.assertFalse(self.root.exists())
        self.assertFalse(self.launcher.exists())

    def test_late_collision_retains_new_owner_file(self):
        publish = cli.publish
        def collide(path, data, mode):
            if path == self.marker:
                path.write_bytes(b'owner')
            return publish(path, data, mode)
        with patch.object(cli, 'publish', side_effect=collide), self.assertRaises(FileExistsError):
            cli.install(self.home, keep_loaded=True)
        self.assertEqual(self.marker.read_bytes(), b'owner')
        self.assertFalse(self.root.exists())
        self.assertFalse(self.launcher.exists())
        self.assertFalse(any(self.units.iterdir()))


if __name__ == '__main__':
    unittest.main()
