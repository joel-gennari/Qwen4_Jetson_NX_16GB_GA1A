from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import unittest
from quality.ista108.client import request
from quality.ista108.tasks import DEV
from quality.ista109 import bundle, study


class Paired(unittest.TestCase):
    def test_questions(self):
        jobs=study.schedule()
        self.assertEqual(len(jobs),20)
        self.assertEqual({j['name'] for j in jobs},study.answers().keys())
        self.assertFalse(study.answers().keys() & DEV.keys())
        self.assertEqual(list(study.answers().values()),['B','30','18','D','3','22','90','14','22','9'])
        for i,(a,b) in enumerate(zip(jobs[::2],jobs[1::2])):
            self.assertEqual(a['name'],b['name'])
            self.assertEqual(a['arm'],('guided','compact')[i%2])
            x,y=request(a),request(b)
            self.assertNotEqual(x.pop('messages'),y.pop('messages'))
            self.assertEqual(x,y)
            self.assertEqual(x['reasoning_budget_tokens'],512)

    def test_bundle(self):
        with TemporaryDirectory() as d:
            path=Path(d)/'lab'
            bundle.build(path)
            subprocess.run(['bash','-n',path/'run'],check=True)
            script=(path/'run').read_text()
            self.assertEqual(script.count('\narm '),1)
            self.assertIn('arm 1 tuned 4 0',script)
            self.assertEqual(script.count('\nowner_idle\n'),2)
            self.assertIn('start 9>&-',script)
            self.assertEqual(json.loads((path/'tasks.json').read_text()),study.schedule())
            self.assertFalse((path/'study.py').exists())

    def test_promotion_rule(self):
        from quality.ista109.report import decision
        a=dict(passed=['quota'],format_errors=[],cutoffs=[],signal_mismatches=[])
        b=dict(a,passed=['quota','chips','dance'])
        self.assertTrue(decision(a,b)['qualifies_for_retest'])
        for change in (dict(passed=['stage','dance','chips']),dict(format_errors=['plates']),
                       dict(signal_mismatches=['plates']),dict(passed=['quota','chips'])):
            self.assertFalse(decision(a,dict(b,**change))['qualifies_for_retest'])
