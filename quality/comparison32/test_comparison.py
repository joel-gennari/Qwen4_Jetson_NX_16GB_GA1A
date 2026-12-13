"""Cross-check published totals without access to any generated code."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from quality.comparison32 import score
from quality.public32.cases import cases
from quality.public32.prepare import NAMES


class Comparison(unittest.TestCase):
    def test_format_diagnostic_cannot_change_primary(self):
        answers = [dict(status='format', checks={'parse': 1}, grade_s=0),
                   dict(status='pass', checks={'pass': 1}, grade_s=0)]
        with patch.object(score, 'assess', side_effect=answers):
            row = score.score(18, '```python\ndef f(): return 1\n```\nextra explanation')
        self.assertEqual(row['status'], 'format')
        self.assertEqual(row['code_only']['status'], 'pass')

    def test_reviewed_results(self):
        folder = Path('results/2026-12-13')
        data = json.loads((folder / 'lab-32-compare/grades.json').read_text())
        local = json.loads((folder / 'lab-32/summary.json').read_text())
        matched = set(NAMES) - {40, 68}
        for model, expected in [('sonnet', (11, 9, 10)), ('opus', (8, 7, 9))]:
            rows = data[model]
            self.assertEqual([r['id'] for r in rows], list(NAMES))
            for row in rows:
                self.assertEqual(sum(row['checks'].values()), len(list(cases(row['id']))))
                self.assertRegex(row['sha256'], '^[a-f0-9]{64}$')
            solved = {r['id'] for r in rows if r['status'] == 'pass'}
            code = {r['id'] for r in rows if r.get('code_only', r)['status'] == 'pass'}
            self.assertEqual((len(solved), len(solved & matched), len(code & matched)), expected)
        for arm, count in [('raw', 8), ('checked', 8), ('checked_with_six_reviews', 9)]:
            self.assertEqual(len(set(local[arm]['solved']) & matched), count)
