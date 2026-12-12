import hashlib
import json
import unittest
from copy import deepcopy

from quality.accuracy26.grade import first
from quality.accuracy26.prepare import requests
from quality.accuracy26.report import ROOT, check_run, group, summary
from quality.accuracy26.sweep import schedule


class Sweep(unittest.TestCase):
    def test_schedule(self):
        jobs = requests()
        frozen = hashlib.sha256((json.dumps(jobs)+'\n').encode()).hexdigest()
        self.assertEqual(frozen, '9b3aead57e73b141f080863d6dcb204b3202c8c6a03d3b56310aa9a147d090ff')
        for width in range(1, 5):
            scheduled = list(schedule(jobs, width))
            self.assertEqual(len(scheduled), 33 if width == 4 else 24)
            self.assertEqual([mode for _, mode, _ in scheduled[:6]],
                             ['direct', 'coding', 'edits', 'edits', 'coding', 'direct'])
            for i, (name, mode, data) in enumerate(scheduled):
                original = dict(jobs)[name]
                self.assertEqual(data.pop('qwen4_mode', None), 'coding' if mode == 'coding' else None)
                self.assertEqual(data, dict(original, presence_penalty=1.5 if i < 24 else 0))
                self.assertNotIn('qwen4_depth', data)
                self.assertFalse(data['chat_template_kwargs']['enable_thinking'])

    def test_first_difference(self):
        self.assertIsNone(first([1, 3], [1, 3]))
        self.assertEqual(first([1, 3], [1, 2]), 2)
        self.assertEqual(first([1, 3], [1]), 2)
        self.assertEqual(first([], [1]), 1)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.run = json.loads((ROOT/'depth4.json').read_text())

    def test_invalid(self):
        check_run(self.run, 4)
        for index, changed in [(0, dict(proposed=1)), (1, dict(peak=3)), (2, dict(route='coding')),
                               (0, dict(observed=True)), (0, dict(cached=1)), (0, dict(passed=81)),
                               (0, dict(prompt_sha256='')), (24, dict(penalty=1.5))]:
            data = deepcopy(self.run)
            data['rows'][index].update(changed)
            with self.assertRaises(ValueError):
                check_run(data, 4)
        for changed in [dict(min_MiB=1199), dict(max_C=75), dict(samples=3)]:
            with self.assertRaises(ValueError):
                check_run(dict(self.run, **changed), 4)

    def test_position_validation(self):
        rows = self.run['rows'][:24]
        rows[1]['first_vs_direct'] = None
        with self.assertRaises(ValueError):
            group(rows)

    def test_replay(self):
        self.assertEqual(summary(ROOT), json.loads((ROOT/'summary.json').read_text()))
