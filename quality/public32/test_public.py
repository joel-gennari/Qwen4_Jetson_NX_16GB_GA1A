import io
import json
import runpy
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from quality.public32.cases import assess, cases
from quality.public32.prepare import NAMES, prompts
from quality.public32.report import OUT, REVIEW, group, report


class Design(unittest.TestCase):
    def test_diversity_and_counts(self):
        counts = []
        for index in NAMES:
            fixtures = list(cases(index))
            counts.append(len(fixtures))
            self.assertEqual(len({json.dumps(a) for a, _ in fixtures}), len(fixtures))
        self.assertEqual(counts, [882, 3907, 407, 782, 874, 3907, 900, 472, 162, 42, 1862, 3609])

    def test_independent_edge_cases(self):
        probes = {
            18: (['ababa', 'aba'], 2),
            40: ([[1, -1, 2, -3, 2]], True),
            59: ([997**2], 997),
            68: ([[6, 0, 0, 3]], [0, 1]),
            109: ([[1, -3, -2, -1, 0]], True),
            114: ([[-4, 1, -4, 3, -2]], -7),
            119: ([['))', '((']], 'Yes'),
            124: (['02-29-2025'], True),
            129: ([[[1, 4], [3, 2]], 5], [1, 3, 1, 3, 1]),
            147: ([6], 4),
            154: (['vderafx', 'dare'], False),
            158: ([['d', 'bca', 'abca', 'abab']], 'abca'),
        }
        self.assertEqual(probes.keys(), NAMES.keys())
        for index, fixture in probes.items():
            self.assertIn(fixture, list(cases(index)), index)

    def test_changed_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'bad'
            path.write_bytes(b'unknown')
            with self.assertRaises(ValueError):
                prompts(path)

    def test_cutoffs_do_not_execute(self):
        with patch('quality.public32.cases.grade') as grade:
            self.assertEqual(assess(18, '', 'length')['status'], 'cutoff')
            self.assertEqual(assess(18, '', 'error')['status'], 'failed')
            grade.assert_not_called()

    def test_dry_run(self):
        source = Path(__file__).with_name('client.py')
        with patch.dict('sys.modules', {k: unittest.mock.Mock() for k in
                                      ['answer_check', 'clarification', 'transport', 'short']}):
            driver = runpy.run_path(str(source))
        self.assertEqual(driver['REVIEW'], REVIEW)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = json.dumps([dict(id=i, prompt='task') for i in NAMES])
            (root/'tasks.json').write_text(data)
            driver['payload'].return_value = {'messages': []}
            driver['clarification'].planning.return_value = {}
            driver['clarification'].parse.side_effect = [ValueError()] + [{'ask': ''}]*11
            driver['call'].return_value = ('answer', dict(finish='stop', thought=True))
            stdout = io.StringIO()
            with patch.dict(driver['run'].__globals__, TASKS=driver['hashlib'].sha256(data.encode()).hexdigest()), \
                    redirect_stdout(stdout), patch('signal.signal'):
                driver['run'](root)
            rows = [json.loads(line) for line in stdout.getvalue().splitlines()]
            self.assertEqual(len(rows), 40)
            self.assertEqual(rows[1]['decision'], 'invalid')
            self.assertEqual([r['stage'] for r in rows if r['id'] == 18], ['raw', 'check'])


class Evidence(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((OUT/'run.json').read_text())

    def test_replay(self):
        result = report(self.data)
        self.assertEqual(result, json.loads((OUT/'summary.json').read_text()))
        for key, stages, ids in [('raw', ['raw'], NAMES), ('checked', ['check', 'warm'], NAMES),
                                 ('before_review', ['check', 'warm'], REVIEW),
                                 ('after_review', ['check', 'warm', 'review'], REVIEW)]:
            rows = [r for r in self.data['rows'] if r['id'] in ids and r['stage'] in stages]
            total = sum(r['wall_s'] + r.get('grade_s', 0) for r in rows)
            self.assertEqual(result[key]['calls'], len(rows))
            self.assertEqual(result[key]['total_s'], round(total, 3))
            solved = sum(r['stage'] == stages[-1] and r['status'] == 'pass' for r in rows)
            self.assertEqual(result[key]['solves_per_hour'], round(3600*solved/total, 2))

    def test_incomplete_or_changed(self):
        rows = self.data['rows']
        for bad in [rows[:-1], rows[::-1], rows + [rows[0]],
                    [dict(rows[0], checks={'pass': 1}), *rows[1:]],
                    [dict(rows[0], cache_n=3), *rows[1:]]]:
            with self.assertRaises(ValueError):
                group(bad)

    def test_preselected_reviews_cost_every_call(self):
        mixed = report(self.data)['checked_with_six_reviews']
        rows = [r for r in self.data['rows'] if r['stage'] != 'raw']
        self.assertEqual(mixed['calls'], len(rows))
        total = sum(r['wall_s'] + r.get('grade_s', 0) for r in rows)
        self.assertEqual(mixed['total_s'], round(total, 3))
        selected = sorted(r['id'] for r in rows
                          if r['stage'] == ('review' if r['id'] in REVIEW else 'warm')
                          and r.get('status') == 'pass')
        self.assertEqual(mixed['solved'], selected)
