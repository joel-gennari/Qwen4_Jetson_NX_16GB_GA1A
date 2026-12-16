"""Offline release checks with disposable keys, signed packages and simulated GitHub assets."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import MagicMock, patch

from ga1a_os import package, release, updates
from ga1a_os.test_updates import Home
from tools.prepare_release import sign


class DownloadTests(Home):
    def test_restricted_redirect_and_stream(self):
        items = [dict(id=42, name='fixture', size=3, state='uploaded')]
        responses = [MagicMock(status=status) for status in (302, 200)]
        responses[0].getheader.return_value = 'https://release-assets.githubusercontent.com/file?temporary=1'
        responses[1].read.return_value = b'123'
        with patch.object(release, 'HTTPSConnection') as factory:
            first, second = MagicMock(), MagicMock()
            factory.side_effect = [first, second]
            for client, response in zip((first, second), responses):
                client.getresponse.return_value.__enter__.return_value = response
            self.assertEqual(release.asset(items, 'fixture', 3), b'123')
            first.request.assert_called_once_with(
                'GET', updates.REPOSITORY + '/releases/assets/42',
                headers={'User-Agent': 'GA1A', 'Accept': 'application/octet-stream'})
            self.assertEqual(factory.call_args.args, ('release-assets.githubusercontent.com',))
            self.assertEqual(second.request.call_args.args, ('GET', '/file?temporary=1'))
            responses[1].read.assert_called_once_with(4)

    def test_bad_redirect_metadata_truncation_and_oversize(self):
        items = [dict(id=1, name='fixture', size=3, state='uploaded')]
        with patch.object(release, 'HTTPSConnection') as factory:
            for assets in ([], items * 2, [items[0] | dict(id=True)], [items[0] | dict(size=4)]):
                with self.assertRaises(ValueError):
                    release.asset(assets, 'fixture', 3)
            factory.assert_not_called()
            response = factory.return_value.getresponse.return_value.__enter__.return_value
            response.status = 302
            for url in ('http://objects.githubusercontent.com/file', 'https://example.invalid/',
                        'https://objects.githubusercontent.com@example.invalid/file', '/other'):
                response.getheader.return_value = url
                with self.assertRaises(ValueError):
                    release.asset(items, 'fixture', 3)
            response.status = 200
            for response.read.return_value in (b'12', b'1234'):
                with self.assertRaises(ValueError):
                    release.asset(assets=items, name='fixture', limit=3)


class SignedTests(Home):
    def setUp(self):
        super().setUp()
        self.key = self.home / 'test.key'
        self.pub = self.home / 'test.pub'
        subprocess.run([release.OPENSSL, 'genrsa', '-out', self.key, '3072'], capture_output=True, check=True)
        self.key.chmod(0o600)
        subprocess.run([release.OPENSSL, 'rsa', '-in', self.key, '-pubout', '-out', self.pub],
                       capture_output=True, check=True)
        self.patch(release, 'PUBLIC', self.pub)
        self.patch(updates, 'current', lambda: '1.11.0')
        self.root = self.home / '.local/share/ga1a-local'
        self.metadata = self.patch(updates, 'github', MagicMock())
        self.payload = {}
        self.download = self.patch(release, 'asset', MagicMock(side_effect=lambda _, n, limit: self.payload[n]))
        self.output = StringIO()

    def patch(self, obj, name, value):
        context = patch.object(obj, name, value)
        self.addCleanup(context.stop)
        return context.start()

    def publish(self, version):
        archive = self.home / f'ga1a-{version}.pyz'
        files = package.contents()
        files['ga1a_os/release.pub'] = self.pub.read_bytes()
        with patch.object(package, 'contents', return_value=files):
            package.build(archive, version)
        sign(self.key, archive)
        self.metadata.return_value = dict(tag_name='v' + version, draft=False, prerelease=False, assets=[])
        self.payload = {archive.name: archive.read_bytes(), archive.name+'.sig': archive.with_suffix('.pyz.sig').read_bytes()}
        return archive

    def run_update(self, *args, ok=True):
        with redirect_stdout(self.output), redirect_stderr(self.output):
            result = updates.command_line(list(args or ('update', '--install')))
        self.assertEqual(result, 0 if ok else 1, self.output.getvalue())

    def test_install_upgrade_noop_and_offline_rollback(self):
        old = self.publish('1.11.0')
        self.run_update()
        package.manage(old, 'verify', self.root)
        launcher = self.root / 'current/ga1a'
        subprocess.run(['/bin/sh', launcher, '--help'], check=True, capture_output=True, timeout=10)
        new = self.publish('1.12.0')
        self.run_update()
        package.manage(new, 'verify', self.root)
        self.download.reset_mock()
        self.run_update()
        self.download.assert_not_called()
        self.metadata.side_effect = AssertionError('offline')
        self.run_update('rollback', '--to', '1.11.0')
        package.manage(old, 'verify', self.root)
        self.assertFalse((self.root.parent / 'ga1a-os').exists())

    def test_offline_missing_release_and_unsafe_cache(self):
        self.metadata.return_value = None
        self.run_update(ok=False)
        self.assertFalse(self.root.exists())
        self.metadata.side_effect = TimeoutError('private-url')
        self.run_update(ok=False)
        self.assertNotIn('private-url', self.output.getvalue())
        self.metadata.side_effect = None
        self.publish('1.10.0')
        self.run_update(ok=False)
        self.assertFalse(self.root.exists())
        self.publish('1.11.0')
        self.run_update()
        (self.root / 'archives').rename(self.home / 'moved')
        (self.root / 'archives').symlink_to(self.home / 'moved')
        self.publish('1.12.0')
        self.run_update(ok=False)
        self.assertEqual(os.readlink(self.root / 'current'), 'releases/1.11.0')
        self.assertFalse((self.home / 'moved/1.12.0').exists())

    def test_bad_signatures_and_mismatched_version_never_switch(self):
        old = self.publish('1.11.0')
        self.run_update()
        self.publish('1.12.0')
        original = self.payload.copy()
        for name in original:
            data = original[name]
            for damaged in (data+b'!', data[:-1], bytes([data[0] ^ 1])+data[1:]):
                self.payload[name] = damaged
                with patch.object(package, 'read_package', side_effect=AssertionError('parsed before verification')):
                    self.run_update(ok=False)
                self.payload = original.copy()
        self.metadata.return_value['tag_name'] = 'v1.13.0'
        self.payload = {n.replace('1.12', '1.13'): v for n, v in original.items()}
        self.run_update(ok=False)
        self.assertIn('version differ', self.output.getvalue())
        package.manage(old, 'verify', self.root)
        self.assertFalse((self.root / 'releases/1.12.0').exists())

    def test_interruption_then_retry_and_damaged_rollback(self):
        old = self.publish('1.11.0')
        self.run_update()
        new = self.publish('1.12.0')
        with patch.object(os, 'replace', side_effect=OSError('interrupted')):
            self.run_update(ok=False)
        package.manage(old, 'verify', self.root)
        self.run_update()
        (self.root / 'archives/1.11.0/ga1a.pyz').write_bytes(b'broken')
        self.run_update('rollback', '--to', '1.11.0', ok=False)
        package.manage(new, 'verify', self.root)

    def test_installed_jetson_entry_point(self):
        old = self.publish('1.11.0')
        root = self.home / '.local/share/ga1a-os'
        package.manage(old, 'install', root)
        (self.home / '.local/state/ga1a').mkdir(mode=0o700, parents=True)
        new = self.publish('1.12.0')
        code = """import sys
from pathlib import Path
from ga1a_os import updates, release
updates.github = lambda _: dict(tag_name='v1.12.0', draft=False, prerelease=False, assets=[])
release.asset = lambda _, name, limit: (Path.home() / name).read_bytes()
sys.exit(updates.command_line(['update','--install'], installed=True))
"""
        subprocess.run([sys.executable, '-EsB', '-c', code], cwd=root / 'current',
                       capture_output=True, check=True, timeout=10)
        package.manage(new, 'verify', root)
        self.assertFalse(self.root.exists())
