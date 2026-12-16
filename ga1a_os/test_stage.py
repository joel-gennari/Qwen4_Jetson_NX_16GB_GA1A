from hashlib import sha256
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ga1a_os import stage


class StageTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.out = self.root / 'kit.tar'

    def test_private_repeatable_kit(self):
        stage.build(self.out)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)
        with tarfile.open(self.out) as archive:
            files = {}
            for entry in archive:
                self.assertTrue(entry.isfile())
                self.assertTrue(entry.name.startswith('ga1a-preflight/'))
                name = entry.name.split('/', 1)[1]
                self.assertNotIn('..', Path(name).parts)
                self.assertNotIn(name, files)
                files[name] = archive.extractfile(entry).read()
        checks = files.pop('controls.sha256').decode().splitlines()
        self.assertEqual(checks, [f'{sha256(files[k]).hexdigest()}  {k}' for k in sorted(files)])
        self.assertEqual(files['engine/profile'], files['engine/profile.boost72'])
        self.assertNotEqual(files['engine/profile'], files['engine/profile.boost'])
        self.assertEqual(json.loads(files['baseline.json'])['derived']['passes'], 1464)
        required = files['required.sha256'].decode().splitlines()
        self.assertEqual(len(required), 18)
        self.assertEqual(sum(line.endswith('.gguf') for line in required), 3)
        self.assertTrue(any(line.endswith('bin/llama-server') for line in required))
        self.assertFalse(any(name.endswith('.gguf') or '.so' in name for name in files))
        other = self.root / 'copy.tar'
        stage.build(other)
        self.assertEqual(self.out.read_bytes(), other.read_bytes())

    def test_interrupted_build_and_existing_destination(self):
        with patch.object(tarfile.TarFile, 'addfile', side_effect=OSError('out of space')):
            with self.assertRaises(OSError):
                stage.build(self.out)
        self.assertEqual(list(self.root.iterdir()), [])
        self.out.write_bytes(b'keep')
        with self.assertRaises(FileExistsError):
            stage.build(self.out)
        self.assertEqual(self.out.read_bytes(), b'keep')

    def test_missing_or_unsafe_reference(self):
        with patch.object(stage, 'SNAPSHOT', self.root), self.assertRaises(FileNotFoundError):
            stage.build(self.out)
        self.assertFalse(self.out.exists())
        for name in ('../escape', '/absolute', 'a/../escape', 'a//b', '.'):
            self.out.write_text('0' * 64 + '  ' + name)
            with self.subTest(name=name), self.assertRaises(ValueError):
                stage.manifest([self.out])
        self.out.write_text('0' * 64 + '  file\n' + '1' * 64 + '  ./file\n')
        with self.assertRaisesRegex(ValueError, 'disagree'):
            stage.manifest([self.out])
