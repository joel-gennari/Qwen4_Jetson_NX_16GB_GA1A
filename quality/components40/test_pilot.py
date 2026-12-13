import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path('chat').resolve()))
try:
    from quality.components40.pilot import CASES, trial
finally:
    sys.path.pop(0)


class Pilot(unittest.TestCase):
    def test_every_pair(self):
        for i,(_,_,_,a,b,helper,other) in enumerate(CASES):
            def model(path,body):
                budget = body.get('reasoning_budget_tokens',0)
                if budget==256:
                    reply = ('Task: charge\nPlan: compute | Shared: '+CASES[i][1].split('create ')[-1].split('Create ')[-1].split()[0]+
                             '\nAsk: '+a[0]+' or '+b[0]+'? | Assume: Use '+a[0]+'.')
                elif budget==512:
                    reply = helper+'\n'+other.format(b[1])
                else:
                    reply = helper
                delta = dict(content=reply,reasoning=bool(budget))
                event = dict(choices=[dict(delta=delta,finish_reason='stop')])
                return io.BytesIO(b'data: '+json.dumps(event).encode()+b'\n')
            sample = trial(model,i)
            for key in ('corrected','control','complete','supplied','identified','helper_matches'):
                self.assertTrue(sample[key],(i,key))

    def test_evidence(self):
        record = json.loads(Path('results/2026-12-13/lab-40/summary.json').read_text())
        self.assertEqual(record['cli'],dict(exit=0,sequence=['read_file','attempt_completion'],exact=True))
        self.assertEqual([row['case'] for row in record['pilot']],[case[0] for case in CASES])
        self.assertTrue(all(row['asked'] and row['complete'] and row['corrected'] and row['control']
                            for row in record['pilot']))
        self.assertEqual([row['case'] for row in record['pilot'] if row['supplied']],['minutes','rebate'])
        for run in record['guard'].values():
            self.assertLess(run['max_C'],75)
            self.assertGreaterEqual(run['min_MiB'],1200)
            self.assertTrue(all(r['thinking']==bool(r['budget']) for r in run['calls']))
        self.assertEqual([r['budget'] for r in record['guard']['components40']['calls']],
                         [256,0,512,512,512,256,512,512,512,256,0,512,512,512,256,512,512])
