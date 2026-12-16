"""Exercise the offline budget using saved public counters and disposable copies."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from ga1a_os import baseline


class BaselineTests(unittest.TestCase):
    def test_saved_budget(self):
        result = baseline.report()
        measured = result['round73']
        self.assertEqual((measured['requests'], measured['tokens'], measured['proposals']),
                         (6, 5647, 5856))
        self.assertEqual(measured['generation_tps'], 52.5685)
        self.assertEqual(measured['request_tps'], 49.2783)
        self.assertEqual(measured['median_first_s'], 1.26174)
        self.assertEqual(result['round72_matched']['accepted'], 4177)
        self.assertEqual(result['derived'], dict(acceptance_pct=71.329, passes=1464,
                         ms_per_pass=73.376, tokens_per_pass=3.857,
                         ms_per_token=19.023, residual_ms=22.995))

    def test_reject_mismatches(self):
        task = baseline.blocks()[0][0]
        current = baseline.RESULTS / 'lab-73/boost0.jsonl'
        previous = baseline.RESULTS / 'lab-72/comparison/1.jsonl'
        row = json.loads(current.read_text().splitlines()[0])
        prior = next(r for r in map(json.loads, previous.read_text().splitlines())
                     if r['case'] == row['name'])
        self.assertEqual(baseline.checked_pair(row, prior, task, 0), 622)
        for change in (dict(answer_sha256='0' * 64), dict(prompt_sha256='0' * 64),
                       dict(first_s=float('nan')), dict(prompt_ms=-1), dict(finish='length'),
                       dict(cache_n=1), dict(prompt_n=115)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                baseline.checked_pair(row | change, prior, task, 0)
        for change in (dict(draft_n_accepted=623), dict(draft_n_accepted=622.0),
                       dict(draft_n=793)):
            modified = prior | dict(timings=prior['timings'] | change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                baseline.checked_pair(row | dict(draft_n=modified['timings']['draft_n']),
                                      modified, task, 0)

    def test_duplicate_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for path in ('lab-73/boost0.jsonl', 'lab-72/comparison/1.jsonl'):
                dest = root / path
                dest.parent.mkdir(parents=True)
                shutil.copyfile(baseline.RESULTS / path, dest)
            rows = [s for s in dest.read_text().splitlines() if json.loads(s)['case'] == 'stock']
            dest.write_text('\n'.join(rows * 2))
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                baseline.report(root)
