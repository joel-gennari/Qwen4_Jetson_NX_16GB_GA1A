"""Failure labels supplement the original scores and carry no answer fragments."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from pairs import compare, diagnostic, measure

sys.path.append(str(Path(__file__).resolve().parents[1]))
from bench import check
from coding import syntax


class Diagnostic(unittest.TestCase):
    def test_python(self):
        for text, label in [
            ('def sample(): pass', 'parsed'),
            ('```python\ndef sample(): pass\n```', 'parsed'),
            ('```py\ndef sample(: pass\n```', 'fenced_syntax_error'),
            ('def sample(: pass', 'plain_parse_error'),
            ('```python\ndef sample(): pass', 'extraction_failed'),
            ('```python3\ndef sample(): pass\n```', 'extraction_failed'),
            ('```python\n\n```', 'extraction_failed'),
            ('class Wrapper:\n    def sample(self): pass', 'missing_top_level_function'),
        ]:
            with self.subTest(label=label):
                score = dict(finish='stop', syntax=syntax(text))
                self.assertEqual(diagnostic(score, text), label)
                self.assertEqual(diagnostic(dict(score, finish='length'), text), 'truncated')
        edit = dict(finish='stop', reference_ast=False)
        self.assertEqual(diagnostic(edit,'x=2'), 'edit_mismatch')
        self.assertEqual(diagnostic(dict(edit,reference_ast=True),'x=1'), 'matched_edit')

    def test_json(self):
        for answer, label in [('[7,4,1]', 'correct_json'), ('[7,4]', 'wrong_json_value'),
                              ('[NaN]', 'malformed_json'), ('[7, 4, 1,]', 'malformed_json'),
                               ('{"x":1}', 'wrong_json_type')]:
            row = dict(finish='stop',correct=check([7,4,1],answer))
            self.assertEqual(diagnostic(row,answer), label)
            self.assertEqual(diagnostic(dict(row,finish='length'),answer), 'truncated')

    def test_no_answer_text_in_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp)/'server'
            log.touch()
            def generate(port, task, repeat):
                with log.open('a') as stream:
                    stream.write('qwen4_route=coding\n')
                return dict(case=task[0], answer='```python\ndef PRIVATE_MARKER(:\n```',
                            finish='stop', correct=False, timings=dict(cache_n=0))
            out = io.StringIO()
            with patch.object(compare,'benchmark'), patch('bench.generate',generate), contextlib.redirect_stdout(out):
                measure(log, ('sphere','quota'))
            self.assertNotIn('PRIVATE_MARKER',out.getvalue())
            code, check_row = map(json.loads,out.getvalue().splitlines())
            self.assertFalse(code['syntax'])
            self.assertFalse(check_row['correct'])
            self.assertEqual(code['diagnostic'],'fenced_syntax_error')
            self.assertEqual(check_row['diagnostic'],'malformed_json')
