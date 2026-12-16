"""Offline checks for the private minimal-Linux payload."""
from hashlib import sha256
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from ga1a_os import image, package


class ImageTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name).resolve()
        self.installer = self.path / 'ga1a.pyz'
        self.output = self.path / 'ga1a.tar'

    @patch('os.geteuid', return_value=501)
    def test_reproducible_overlay(self, uid):
        digest = package.build(self.installer, '1.4.0')
        checksum = image.build(self.installer, self.output, digest)
        self.assertEqual(checksum, sha256(self.output.read_bytes()).hexdigest())
        self.assertEqual(checksum, image.build(self.installer, self.path / 'second.tar', digest))
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)
        with tarfile.open(self.output) as tar:
            names = ['ga1a.pyz', 'image.py', 'IMAGE.md', 'SHA256SUMS']
            self.assertEqual(tar.getnames(), ['opt/ga1a'] + ['opt/ga1a/' + n for n in names])
            folder, *members = tar.getmembers()
            self.assertTrue(folder.isdir() and folder.mode == 0o700)
            self.assertTrue(all(m.isfile() and m.mode == 0o600 for m in members))
            data = {name: tar.extractfile(m).read() for name, m in zip(names, members)}
            self.assertEqual(data['ga1a.pyz'], self.installer.read_bytes())
            self.assertEqual(data['SHA256SUMS'].decode().splitlines(),
                             [sha256(data[n]).hexdigest() + '  ' + n for n in names[:-1]])
        with self.assertRaises(FileExistsError):
            image.build(self.installer, self.output, digest)
        self.assertEqual(checksum, sha256(self.output.read_bytes()).hexdigest())

    @patch('os.geteuid', return_value=501)
    def test_refuse_extra_files_forged_hashes_and_links(self, uid):
        digest = package.build(self.installer, '1.4.0')
        self.output.symlink_to(self.path / 'absent')
        with self.assertRaises(FileExistsError):
            image.build(self.installer, self.output, digest)
        self.assertTrue(self.output.is_symlink())
        self.output.unlink()
        alias = self.path / 'alias.pyz'
        alias.symlink_to(self.installer)
        with self.assertRaises(ValueError):
            image.build(alias, self.output, digest)
        with zipfile.ZipFile(self.installer, 'a') as archive:
            archive.writestr('unexpected', b'unapproved')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            image.build(self.installer, self.output, digest)
        with self.assertRaisesRegex(ValueError, 'trusted checkout'):
            image.build(self.installer, self.output, sha256(self.installer.read_bytes()).hexdigest())
        self.assertFalse(self.output.exists())

    @patch('os.geteuid', return_value=0)
    def test_no_root(self, uid):
        with self.assertRaisesRegex(ValueError, 'regular user'):
            image.build(self.installer, self.output, '0' * 64)

    def linux(self, arch):
        for name, val in [('system', 'Linux'), ('machine', arch),
                          ('freedesktop_os_release', {'ID': 'ubuntu', 'VERSION_ID': '22.04'})]:
            mock = patch.object(image.platform, name, return_value=val)
            mock.start()
            self.addCleanup(mock.stop)

    def test_host(self):
        self.linux('x86_64')
        for name in image.BSP_FILES:
            source = self.path / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.touch()
        opt = self.path / 'rootfs/opt'
        opt.mkdir(parents=True)
        image.check_host(self.path)
        self.assertEqual(list(opt.iterdir()), [])
        (opt / 'ga1a').symlink_to('missing')
        with self.assertRaisesRegex(ValueError, 'occupied'):
            image.check_host(self.path)
        (opt / 'ga1a').unlink()
        opt.rmdir()
        opt.symlink_to(self.path)
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            image.check_host(self.path)
        source.unlink()
        with self.assertRaisesRegex(ValueError, 'Missing BSP'):
            image.check_host(self.path)

    @patch('shutil.which', return_value='/usr/bin/program')
    def test_after_boot(self, which):
        self.linux('aarch64')
        release = self.path / 'etc/nv_tegra_release'
        board = self.path / 'proc/device-tree/compatible'
        cuda = self.path / 'usr/local/cuda/lib64/libcudart.so.12'
        for file in (release, board, cuda):
            file.parent.mkdir(parents=True)
        release.write_text('# R36 (release), REVISION: 5.0, ...')
        board.write_bytes(b'nvidia,p3768-0000+p3767-0000\0nvidia,p3767-0000\0')
        with self.assertRaisesRegex(ValueError, 'CUDA'):
            image.check_target(self.path)
        cuda.touch()
        image.check_target(self.path)
        which.return_value = None
        with self.assertRaisesRegex(ValueError, 'Missing bash'):
            image.check_target(self.path)
        board.write_bytes(b'nvidia,p3767-0000\0')
        with self.assertRaisesRegex(ValueError, 'carrier'):
            image.check_target(self.path)
        release.write_text('# R36 (release), REVISION: 4.0, ...')
        with self.assertRaisesRegex(ValueError, 'Jetson Linux'):
            image.check_target(self.path)
        with patch.object(image.platform, 'machine', return_value='x86_64'):
            with self.assertRaisesRegex(ValueError, 'aarch64'):
                image.check_target(self.path)


if __name__ == '__main__':
    unittest.main()
