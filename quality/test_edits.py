import itertools
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from quality import edits


class Edits(unittest.TestCase):
    def test_split_and_reference_integrity(self):
        self.assertFalse(edits.DEV.keys() & edits.HELDOUT.keys())
        for split, count in (("dev", 1), ("heldout", 6)):
            rendered = edits.prompts(split)
            self.assertEqual(len(rendered), count * 3)
            for lang in ("py", "cpp", "js"):
                self.assertEqual(sum(task.startswith(lang + "_") for task in rendered), count)
            for task, edit in edits.SPLITS[split].items():
                with self.subTest(task=task):
                    before = edits.originals(edit)
                    self.assertEqual(list(before), list("AB"[:len(edit.replacements)]))
                    self.assertIn(edit.source, rendered[task])
                    self.assertGreaterEqual(len(edit.witnesses), 2)
                    for lines in itertools.product(*edit.replacements):
                        for line in lines:
                            self.assertNotIn(line, rendered[task])
                        answer = json.dumps(dict(zip(before, lines, strict=True)))
                        metrics = edits.grade(task, answer)
                        self.assertTrue(metrics["valid"] and metrics["matched"])
                        self.assertEqual(metrics["changed_lines"], len(before))
                        self.assertEqual(metrics["passed"], len(edit.witnesses))
                    original = edits.grade(task, json.dumps(before))
                    self.assertFalse(original["matched"] or original["review"])
                    self.assertEqual(original["changed_lines"], 0)
                    self.assertGreater(original["failed"], 0)
                    self.assertEqual(original["unscored"], 0)

    def test_invalid_replies(self):
        for text in (None, "[]", '{"A":"line","A":"duplicate"}', '{"A":null}',
                     '{"A":"line","B":"extra"}', '{}', '{"A":"  "}', '{"A":"x\\ny"}',
                     '{"A":"x\\n"}', '```json\n{"A":"line"}\n```', 'x' * 20000):
            metric = edits.grade("py_batches", text)
            self.assertFalse(metric["valid"] or metric["matched"] or metric["review"])
            self.assertEqual(metric["unscored"], 2)

    def test_cutoff_and_incomplete(self):
        answer = '{"A":"return (n + size - 1) // size"}'
        metric = edits.grade("py_batches", answer, "length")
        self.assertTrue(metric["valid"] and metric["cutoff"])
        self.assertFalse(metric["matched"])
        self.assertEqual(metric["unscored"], 2)
        with self.assertRaises(ValueError):
            edits.grade("py_batches", answer, None)

    def test_partial_and_unknown_are_unscored(self):
        for line in ("continue", "dp[j] = int(False)", "raise RuntimeError('discard')"):
            metric = edits.grade("py_paths", json.dumps({"B": line, "A": "dp[0] = 1"}))
            self.assertTrue(metric["valid"] and metric["review"])
            self.assertEqual(metric["matched_lines"], 1)
            self.assertEqual(metric["unscored"], 2)
            self.assertNotIn("discard", str(metric))

    def test_frozen_changes_block_prompting_and_scoring(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("frozen.sha256", "cases.py", "__init__.py"):
                (folder / name).write_bytes((edits.HERE / name).read_bytes())
            (folder / "cases.py").write_text("changed")
            with patch.object(edits, "HERE", folder):
                with self.assertRaises(ValueError):
                    edits.prompts()
                with self.assertRaises(ValueError):
                    edits.grade("py_batches", "{}")
