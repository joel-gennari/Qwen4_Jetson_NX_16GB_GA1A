import json
import unittest
from quality.review44.report import OUT, summary


class RecordTests(unittest.TestCase):
    def test_original_and_replay(self):
        data = json.loads((OUT/'runs.json').read_text())
        results = summary(data)
        self.assertEqual(results,json.loads((OUT/'summary.json').read_text()))
        self.assertEqual(results['review']['unavailable'],4)
        self.assertEqual(results['replay']['flagged_faults'],['css','js','sql','ts'])
        self.assertEqual(results['replay']['flagged_controls'],[])
        self.assertEqual(results['prompt']['within_one_second'],0)
        self.assertEqual(results['generation']['within_one_second'],3)
        data['replay']['rows'].pop()
        with self.assertRaises(ValueError):
            summary(data)
