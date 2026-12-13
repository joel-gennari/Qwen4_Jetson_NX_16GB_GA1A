"""Check the stored selection, solve accounting and interruption pairs."""
import json
import unittest
from quality.idle42.report import OUT, summarize


def read(name):
    return json.loads((OUT/name).read_text())


class Replay(unittest.TestCase):
    def test_replay(self):
        summary = summarize(read('run.json'))
        self.assertEqual(summary,read('summary.json'))
        self.assertEqual(summary['focused']['calls'],4)
        self.assertEqual(summary['focused']['losses'],[])
        self.assertEqual(summary['lost_manual_solves'],[])
        self.assertEqual(summary['manual']['losses'],['reef'])
        self.assertEqual(summary['prior'],dict(correct_quiet=15,incorrect_quiet=5))

    def test_invalid_data(self):
        data = read('run.json')
        data['rows'][0]['flag'] = not data['rows'][0]['flag']
        with self.assertRaisesRegex(ValueError,'selection'):
            summarize(data)
        data['rows'].pop()
        with self.assertRaisesRegex(ValueError,'Incomplete'):
            summarize(data)

    def test_control(self):
        data = read('run.json')
        control = read('control.json')
        for run in (data,control):
            self.assertLess(run['max_C'],75)
            self.assertGreaterEqual(run['min_MiB'],1200)
            self.assertGreater(run['samples'],0)
        self.assertEqual([r['name'] for r in control['rows']],
                         [r['name'] for r in data['rows'] if r['flag']])
        for row in control['rows']:
            for mode in ('empty','card'):
                self.assertIn(row[mode]['status'],('same','different'))
                self.assertGreater(row[mode]['seconds'],0)

    def test_interrupted(self):
        rows = read('interruptions.json')
        self.assertEqual([(r['chars'],r['pair']) for r in rows],
                         [(n,k) for n in (40,12000) for k in range(1,4)])
        for row in rows:
            self.assertLessEqual(row['interrupted_s']-row['control_s'],1)
