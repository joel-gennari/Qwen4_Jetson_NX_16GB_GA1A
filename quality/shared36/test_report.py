import json
import unittest

from quality.shared36.report import OUT, RUN, body, compare, overlap, totals


class SharedTests(unittest.TestCase):
    def test_ignore_noncode(self):
        source = '''```python
def check(x):
    """Documentation."""
    # Explanation
    if x:   # Trailing note
        return "#"
    return x
```'''
        self.assertEqual(body(source), ['    if x:', '        return "#"', '    return x'])

    def test_matching_lines(self):
        self.assertEqual(overlap('aab', 'aba'), dict(lines=3, prefix=1, in_order=2))
        self.assertEqual(overlap('abc', 'bac'), dict(lines=3, prefix=0, in_order=2))

    def test_replay(self):
        data = json.loads((OUT/'overlap.json').read_text())
        rows = json.loads(RUN.read_text())['rows']
        self.assertEqual(totals(rows, data['tasks']), data['totals'])
        with self.assertRaises(ValueError):
            compare(rows, ['changed'])
        with self.assertRaises(ValueError):
            totals(rows, {})
