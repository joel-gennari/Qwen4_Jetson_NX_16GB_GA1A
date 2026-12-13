import json
import unittest
from unittest.mock import patch

from quality.stock35.cases import VALUES
from quality.stock35 import report


class Scoring(unittest.TestCase):
    def test_diagnostic_is_separate(self):
        block = '```python\ndef cap(n):\n    if n < 0: raise ValueError()\n    return 0\n```'
        with patch.object(report, 'grade', return_value=['wrong']) as mock:
            self.assertIsNone(report.diagnostic('cap', block+'\n'+block))
            self.assertEqual(report.diagnostic('cap', block+'\nMore prose.'), {'wrong': 1})
            self.assertIn('return None', mock.call_args.args[1])
            self.assertNotIn('More prose', mock.call_args.args[1])

    def test_formats(self):
        answer = json.dumps(VALUES['ledger'])
        for text, status in [(answer, 'pass'), ('\n'+answer, 'pass'), ('```'+answer+'```', 'format'),
                             (answer.replace('0', 'false', 1), 'wrong'), ('[]', 'wrong')]:
            self.assertEqual(report.score('ledger', text, 'stop'), {status: 1})
        self.assertEqual(report.score('ledger', answer, 'length'), {'cutoff': 1})
        with patch.object(report, 'grade', return_value=['pass', 'wrong']) as mock:
            for name, func in [('queue', 'enqueue'), ('escape', 'split_bar')]:
                self.assertEqual(report.score(name, 'candidate', 'stop'), {'pass': 1, 'wrong': 1})
                self.assertEqual(mock.call_args.args[0], func)

    def test_count_delay_blocked_and_bad_review(self):
        good = dict(wall_s=2, first_s=1, grade_s=0.1, checks={'pass': 1}, predicted_n=4,
                    predicted_ms=1000, finish='stop', thought=True, cache_n=0)
        bad = dict(good, checks={'wrong': 1}, predicted_ms=2000)
        groups = {('boost','a'): dict(check=good, checked=good, review=bad, decision={'delay_s': 3}),
                  ('boost','b'): dict(check=dict(good,finish='length'), decision={'delay_s': 0})}
        result = report.metrics(groups, ['a','b'], 'boost', 'review')
        self.assertEqual(result['wall_s'], 11)
        self.assertEqual(result['solved'], 0)
        self.assertEqual(result['cutoffs'], 1)
        self.assertEqual(result['tokens_s'], 3.2)
        self.assertEqual(result['failures'], {'a':['wrong'], 'b':['blocked']})
        self.assertEqual(report.metrics(groups, ['a','b'], 'boost', 'checked')['solved'], 1)

    def test_recorded_results(self):
        data = json.loads((report.OUT/'run.json').read_text())
        result = report.summary(data)
        self.assertEqual(result, json.loads((report.OUT/'summary.json').read_text()))
        for engine in ('stock', 'boost'):
            trial = result['matched'][engine]
            self.assertEqual(trial['calls'], 12)
            self.assertEqual(trial['cached'], 0)
            self.assertEqual(trial['thinking_signals'], 12)
            self.assertEqual(sum(result[f'block{i}'][engine]['generated'] for i in range(3)), trial['generated'])
        next(r for r in data['rows'] if r['stage']=='specified')['prompt_sha256'] = 'changed'
        with self.assertRaisesRegex(ValueError, 'Mismatched pair'):
            report.summary(data)
