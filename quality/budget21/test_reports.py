from pathlib import Path
import tempfile
import json
import unittest

from quality.budget21 import depth, depth_report, history, workflow as w
from quality.round19 import evaluate as e, prepare as p

ROOT = Path(__file__).resolve().parents[2]/'results/2026-12-13/lab-21'


class TestReports(unittest.TestCase):
    def test_unmatched_history(self):
        rows = [dict(r,budget=256) for r in p.read(history.BASE/'next.jsonl')]
        history.verify(rows)
        rows[0]['part'] = 1-rows[0]['part']
        with self.assertRaises(ValueError):
            history.verify(rows)

    def test_replay_archive(self):
        self.assertEqual(history.summary(ROOT),json.loads((ROOT/'history.json').read_text()))

    def test_replay_depth(self):
        controls = [r for r in p.read(ROOT/'next.jsonl') if r['budget']==512]
        actual = depth_report.summary(p.read(ROOT/'depth.jsonl'),controls)
        self.assertEqual(actual,json.loads((ROOT/'depth.json').read_text()))

    def test_depth_controls(self):
        controls = [r for r in p.read(ROOT/'next.jsonl') if r['budget']==512]
        rows = [dict(controls[int(pair[0])],passes=int(pair[1]),block=int(pair[0]),
                     load_s=19,peak_C=45,min_MiB=3000,answer_tokens=25) for pair in depth.ORDER]
        result = depth_report.summary(rows,controls)
        self.assertEqual(result['1'],result['3'])
        self.assertEqual(result['3']['estimated_other'],sum(r['tokens'] for r in controls)-75)
        for change in (dict(passes=2),dict(peak_C=76),dict(cached=1),dict(prompt_tokens=1)):
            with self.assertRaises(ValueError):
                depth_report.summary([dict(rows[0],**change)]+rows[1:],controls)

    def test_fresh_replay(self):
        self.assertEqual(w.summary(ROOT),json.loads((ROOT/'summary.json').read_text()))
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ('first','next','combined','verified'):
                records = p.read(ROOT/(name+'.jsonl'))
                if name=='verified':
                    records.pop()
                e.save(folder/(name+'.jsonl'),records)
            with self.assertRaisesRegex(ValueError,'verification'):
                w.summary(folder)
