"""Synthetic stock objects and CUDA commands, no compiler or model needed."""
from hashlib import sha256
import json
from pathlib import Path
import shlex
import tempfile
import unittest
from unittest.mock import patch

from ga1a_os import rebuild as r


class Recipe(unittest.TestCase):
    def test_receipts(self):
        repo = Path(__file__).resolve().parents[1]
        self.assertEqual((repo/'snapshots/2026-12-12-boost/upstream').read_text().strip(), r.PIN)
        results = repo/'results'
        receipts = [(r.STRIPE, results/'2026-12-12/lab-13/dispatch/combined.sha256'),
                    (r.DOWN, results/'2026-12-16/lab-72/build/compile2/link.txt')]
        known = {folder + name: digest for folder, file in receipts
                 for digest, name in map(str.split, file.read_text().splitlines())}
        for name, digest in (r.SOURCES | r.EXTERNAL).items():
            if name.startswith((r.STRIPE, r.DOWN)):
                self.assertEqual(digest, known[name])

    def fixture(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()/'private runtime'
        self.dest = self.root.parent/'export'
        git = patch.object(r.subprocess, 'check_output', return_value=r.PIN+'\n')
        self.git = git.start()
        self.addCleanup(git.stop)
        for pins in (r.SOURCES, r.EXTERNAL, r.COMMANDS):
            restore = patch.dict(pins)
            restore.start()
            self.addCleanup(restore.stop)
        self.stock = [self.root/r.STOCK/f'gpu/{i}.o' for i in range(151)]
        self.stock[0].parent.mkdir(parents=True)
        for path in self.stock:
            path.write_bytes(b'object')
        for pins in (r.SOURCES, r.EXTERNAL):
            for name in pins:
                path = self.root/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(name.encode())
                pins[name] = r.digest(path)
        self.objects = [*self.stock, self.root/r.STRIPE/'mmq-few.o', self.root/r.DOWN/'mmvq.o']
        self.commands(r.STRIPE, 'mmq-few', [])
        self.commands(r.DOWN, 'mmvq', self.objects)

    def commands(self, folder, stem, objects):
        work = self.root/folder
        cc = ['never-execute', '-I'+str(work), '-DGGML_CUDA_USE_GRAPHS', '-arch=sm_87',
              '-c', stem+'.cu', '-o', stem+'.o']
        ld = ['never-link', *map(str, objects), '-o', str(work/'candidate.so')]
        name = folder+'commands.txt'
        (self.root/name).write_text(shlex.join(cc)+'\n'+shlex.join(ld)+'\n')
        r.COMMANDS[name] = r.digest(self.root/name)

    def test_only_pinned_sources_and_normalized_recipe(self):
        self.fixture()
        (self.root/r.DOWN/'other.cu').write_text('do not copy')
        report = r.export(self.root, self.dest)
        self.git.assert_called_once()
        self.assertEqual(self.git.call_args.args[0], ['git', 'rev-parse', 'HEAD'])
        self.assertEqual(report, r.verify(self.dest, report['recipe_sha256']))
        self.assertEqual({str(f.relative_to(self.dest)) for f in self.dest.rglob('*') if f.is_file()},
                         set(r.SOURCES) | {'recipe.json'})
        text = (self.dest/'recipe.json').read_text()
        self.assertNotIn(str(self.root), text)
        data = json.loads(text)
        self.assertEqual(set(data['stock_objects_sha256'].values()), {sha256(b'object').hexdigest()})
        self.assertEqual([s['argv'][-1] for s in data['steps']],
                         ['mmq-few.o', 'mmvq.o', '$RUNTIME/'+r.DOWN+'candidate.so'])
        with self.assertRaises(ValueError):
            r.export(self.root, self.dest)

    def test_refuse_changed_inputs_before_export(self):
        self.fixture()
        self.git.return_value = 'wrong'
        with self.assertRaisesRegex(ValueError, 'revision'):
            r.export(self.root, self.dest)
        self.git.return_value = r.PIN
        for name in [r.DOWN+'packed.cuh', r.STRIPE+'mmq-few.o', r.DOWN+'commands.txt']:
            path = self.root/name
            original = path.read_bytes()
            path.write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError, 'Changed'):
                r.export(self.root, self.dest)
            path.write_bytes(original)
        self.commands(r.DOWN, 'mmvq', self.objects[:-1]+[self.stock[0]])
        with self.assertRaisesRegex(ValueError, 'object inventory'):
            r.export(self.root, self.dest)
        self.assertFalse(self.dest.exists())

    def test_verify_rejects_private_mode_and_content_changes(self):
        self.fixture()
        digest = r.export(self.root, self.dest)['recipe_sha256']
        source = self.dest/r.DOWN/'mmvq.cu'
        source.chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'private'):
            r.verify(self.dest, digest)
        source.chmod(0o600)
        extra = self.dest/'cache'
        extra.mkdir()
        with self.assertRaisesRegex(ValueError, 'contents'):
            r.verify(self.dest, digest)
        extra.rmdir()
        source.write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError, 'Changed'):
            r.verify(self.dest, digest)
        (self.dest/'recipe.json').write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'Changed recipe'):
            r.verify(self.dest, digest)
