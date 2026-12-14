"""Offline checks of the frozen split, prompt boundary and archive checks."""
import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quality.bench51 import data


class DataTests(unittest.TestCase):
    def test_split_and_exclusions(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root/'synthetic.gz'
            rows = [dict(task_id=f'HumanEval/{i}', entry_point=data.NAMES.get(i, 'fn'),
                         prompt=f'item {i}', canonical_solution='hidden') for i in range(164)]
            raw = gzip.compress(b'\n'.join(json.dumps(r).encode() for r in rows))
            source.write_bytes(raw)
            spec = (source.name, hashlib.sha256(raw).hexdigest(), len(rows), 30)
            with patch.dict(data.SUITES, humaneval=spec):
                dev = data._select(root, 'humaneval', 'dev')
                confirm = data._select(root, 'humaneval', 'confirm')
                self.assertEqual(list(dev), list(data._select(root, 'humaneval', 'dev')))
                self.assertEqual((len(dev), len(confirm)), (30, 10))
                self.assertFalse(set(dev) & set(confirm))
                transfer = data._select(root, 'humaneval', 'transfer')
                self.assertEqual(len(transfer), 10)
                self.assertFalse(set(transfer) & (set(dev) | set(confirm) | {f'HumanEval/{i}' for i in data.NAMES}))
                self.assertFalse((set(dev) | set(confirm)) & {f'HumanEval/{i}' for i in data.NAMES})
                with self.assertRaisesRegex(ValueError, 'have changed'):
                    data.load(root, 'humaneval')
                source.write_bytes(raw+b'!')
                with self.assertRaisesRegex(ValueError, 'checksum'):
                    data.load(root, 'humaneval')

    def test_prompt_boundary(self):
        row = dict(prompt='hello\n', question='why?', answer='hidden', kwargs=['hidden'],
                   instruction_id_list=['hidden'], canonical_solution='hidden', test='hidden')
        self.assertEqual(data._prompt('ifeval', row), row['prompt'])
        for suite in data.SUITES:
            prompt = data._prompt(suite, row)
            self.assertNotIn('hidden', prompt)
            self.assertIn(row['question' if suite == 'gsm8k' else 'prompt'], prompt)
        self.assertEqual(data._identity('gsm8k', 4, row), 'gsm8k/4')
        self.assertEqual(data._identity('ifeval', 4, {'key': 911}), 'ifeval/911')

    def test_unknown_split(self):
        with self.assertRaises(ValueError):
            data.load('.', 'ifeval', 'test')

    def test_archive_pins(self):
        guide = Path(data.__file__).parent.parent/'STANDARD_BENCHMARKS.md'
        for name, sha, _, _ in data.SUITES.values():
            self.assertIn(f'{sha}  {name}', guide.read_text())
