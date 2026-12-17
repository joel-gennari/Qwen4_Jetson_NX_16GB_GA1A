import unittest
from ista.repair import repair_request
from quality.ista108.client import request
from quality.ista110.plan import schedule,CHALLENGE
from quality.ista110.repairs import DEV


class Adapter(unittest.TestCase):
    def test_payload_matches_trial(self):
        jobs=schedule(DEV[:1],CHALLENGE)
        for job in jobs[1:4]:
            payload=repair_request(DEV[0].prompt,budget=job['budget'])
            self.assertEqual(payload,request(job))
            self.assertEqual(payload.get('reasoning_budget_tokens',0),job['budget'])
            self.assertTrue(payload['messages'][0]['content'].startswith(DEV[0].prompt+'\n'))
            self.assertEqual(payload['max_tokens'],1024)
            self.assertFalse(payload['cache_prompt'])

    def test_invalid(self):
        for budget in (False,128,2048,'256'):
            with self.assertRaises(ValueError):
                repair_request('repair this',budget=budget)
        with self.assertRaises(ValueError):
            repair_request(' ',budget=256)

    def test_graded_result_is_not_a_retry_signal(self):
        from quality.ista110.retry import choose
        first=dict(arm='direct',name='case',answer_sha256='b'*64)
        gate=dict(first,verdict='pass',seconds=.01)
        self.assertEqual(choose(dict(first,solved=False),gate),'direct')
        self.assertEqual(choose(first,dict(gate,verdict='delivery')),'guided512')

    def test_public_only(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import json
        from quality.ista110 import bundle
        from quality.ista112.repairs import CASES
        with TemporaryDirectory() as d:
            out=Path(d)/'lab'
            bundle.build(out,'challenge')
            self.assertEqual(json.loads((out/'tasks.json').read_text()),schedule(CASES,CHALLENGE))
            self.assertFalse((out/'repairs.py').exists())
            self.assertFalse((out/'test_repairs.py').exists())
            self.assertEqual(len(schedule(CASES,CHALLENGE)),30)
