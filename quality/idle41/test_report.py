"""Protect the original screen and distinguish it from the development replay."""
import json
import unittest
from quality.idle41.report import OUT, report


class Replay(unittest.TestCase):
    def test_replay(self):
        current = report()
        self.assertTrue(current['detector_screen_passed'])
        self.assertEqual(current,json.loads((OUT/'summary.json').read_text()))
        self.assertEqual((current['fixtures'],current['authored_faults']), (24,16))
        self.assertEqual((current['flagged'],current['quiet_controls']), (12,8))

    def test_initial_differences(self):
        first = json.loads((OUT/'initial.json').read_text())
        self.assertEqual((first['flagged'],first['false_alerts']), (10,0))
        changed = [(a['case'], a['outcome'], b['outcome']) for a,b in
                   zip(first['cases'], report()['cases'],strict=True) if a!=b]
        self.assertEqual(changed,[('brook','missed','flagged'),('crest','missed','flagged')])
