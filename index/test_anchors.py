"""Check coverage of the exact declaration in a crowded 10 KB search."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import retrieval


class Anchors(unittest.TestCase):
    def test_declaration_within_focused_excerpt(self):
        cases = (
            ('py', 'calculateFare', 'def calculateFare(cost):'),
            ('js', 'computeTax', 'function computeTax(cost) {'),
            ('cpp', 'dispatchOrder', 'int dispatchOrder(int cost) {'),
        )
        for suffix, symbol, declaration in cases:
            with self.subTest(suffix=suffix), tempfile.TemporaryDirectory() as temp:
                home = Path(temp).resolve()
                with patch.dict(os.environ, HOME=str(home), QWEN4_SEMANTIC='0'):
                    root = home/'demo'
                    subprocess.run(['git', 'init', '-q', str(root)], check=True)
                    comment = '#' if suffix == 'py' else '//'
                    padding = (comment + ' ' + 'x' * 55 + '\n') * 46
                    # The first mention and declaration share one indexed passage.
                    # Three large callers keep the implementation's share at 2,500 bytes.
                    name = 'service.' + suffix
                    body = f'{comment} See {symbol}(cost)\n' + padding + declaration + '\n'
                    body += '    return cost\n' if suffix == 'py' else '    return cost;\n}\n'
                    (root/name).write_text(body)
                    for n in range(3):
                        (root/f'caller{n}.{suffix}').write_text(f'{symbol}(0)\n' + padding * 2)
                    subprocess.run(['git', '-C', str(root), 'add', '.'], check=True)
                    for refreshed in (4, 0):
                        result = retrieval.retrieve(root, symbol, 10000, 4)
                        self.assertEqual(result['refreshed'], refreshed)
                        self.assertLessEqual(result['selected_bytes'], 10000)
                        self.assertEqual(len(result['selection']), 4)
                        row = next(r for r in result['selection'] if r['path'] == name)
                        self.assertLessEqual(row['bytes'], 2500)
                        self.assertLessEqual(row['first_line'], 48)
                        self.assertGreaterEqual(row['last_line'], 48)

    def test_tie_only_and_exact_spelling(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve()
            with patch.dict(os.environ, HOME=str(home)):
                root = home/'demo'
                subprocess.run(['git', 'init', '-q', str(root)], check=True)
                path = root/'service.py'
                path.write_text('dispatch_order(parcel)\n' + '# filler\n'*20 +
                                'def dispatchOrder(cost): pass\n' +
                                '# filler\n'*20 + 'def dispatch_order(cost): pass\n')
                subprocess.run(['git', '-C', str(root), 'add', '.'], check=True)
                for query, expected in [('dispatch_order', 43), ('dispatchOrder', 22),
                                        ('dispatch_order parcel', 1), ('dispatch order', 1)]:
                    row, = retrieval.retrieve(root, query, 40, 1)['selection']
                    self.assertLessEqual(row['first_line'], expected)
                    self.assertGreaterEqual(row['last_line'], expected)
