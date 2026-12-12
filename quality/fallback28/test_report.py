from copy import deepcopy
import json
import unittest

from quality.fallback28.report import ROOT, needs_retry, read, replay, summary


class Fallback(unittest.TestCase):
    def test_replay(self):
        data=summary()
        self.assertEqual(data,json.loads((ROOT/'lab-28-fallback/summary.json').read_text()))
        self.assertEqual(data['off30']['direct_retry']['missed_available_fixes'],['unique_frames'])
        self.assertEqual(data['off12']['selective_short_reviews']['calls'],18)
        self.assertEqual(data['short6']['direct_retry']['calls'],6)

    def test_gate(self):
        self.assertTrue(needs_retry('cutoff',[]))
        self.assertTrue(needs_retry('format',[]))
        self.assertFalse(needs_retry('graded',['pass','pass']))
        self.assertTrue(needs_retry('graded',['pass','wrong']))
        with self.assertRaises(ValueError):
            needs_retry('graded',[])

    def test_hidden_grade_cannot_trigger_a_call(self):
        first=read('lab-27/first.json')
        other=read('lab-27/repeat_short.json')
        names=[r['name'] for r in first]
        expected=replay(names, first, other, conditional=True,review=True)
        changed=deepcopy(first)
        for r in changed:
            if r['checks']:
                r['checks'][2:]=['wrong']*80
                r['status']='wrong'
        self.assertEqual(expected['selected'],replay(names,changed,other,conditional=True,review=True)['selected'])
        with self.assertRaises(ValueError):
            replay(names,first,other[:-1],conditional=True,review=True)

    def test_controls(self):
        rows=[r for r in read('lab-25/fresh.json') if r['name']=='jumps']
        a,b=sorted(rows,key=lambda r:r['direct'])
        self.assertEqual(replay(['jumps'],[a],[b])['calls'],1)
        with self.assertRaises(ValueError):
            replay(['jumps'],[a],[dict(b,prompt_sha256='changed')])
