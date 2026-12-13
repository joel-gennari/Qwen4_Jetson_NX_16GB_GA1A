"""Browser lifetime, isolation and foreground priority at the authenticated API."""
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import urllib.request

import server
import idle_review
from test_answer_check import reply
from test_server import fixture, mock_model

QUESTION='Implement fee(n) in Python.\nassert fee(3) == 7'
WRONG='def fee(n): return n * 2'
RIGHT=WRONG+' + 1'


class Idle(unittest.TestCase):
    def setUp(self):
        self.job=dict(op='send',question=QUESTION,mode='off',idle_review=True)
        self.calls=[]
        self.prompts=[]
        def inspect(prompt):
            self.prompts.append(prompt)
            return '{"concerns":[]}' if 'STAGE: SCAN' in prompt else '{"probes":[]}'
        stub=patch('review_transport.Request.infer',side_effect=inspect)
        stub.start()
        self.addCleanup(stub.stop)
        self.chat=server.Chat(None)
        self.addCleanup(lambda:self.chat.idle.cancel())
        self.answer=WRONG
        self.stop='stop'
        def model(path,body):
            if path=='tokenize':
                return mock_model(path,body)
            self.calls.append(body)
            return reply(self.answer,stop=self.stop)
        for stub in (patch.object(server,'capacity',return_value=32768),
                     patch.object(server,'post',side_effect=model)):
            stub.start()
            self.addCleanup(stub.stop)

    def act(self,**data):
        events=[]
        self.chat.action(data,events.append)
        return events[-1]

    def check(self,key):
        with patch.object(idle_review,'QUIET',0):
            return self.act(op='idle_check',idle_id=key)

    def test_default_no_work_or_unconfirmed_turns(self):
        bare=dict(self.job)
        del bare['idle_review']
        self.assertFalse(self.act(**bare)['idle_id'])
        self.assertFalse(self.act(**dict(self.job,verify=True))['idle_id'])
        self.stop='length'
        self.assertFalse(self.act(**self.job)['idle_id'])
        self.assertIsNone(self.chat.idle.turn)
        with self.assertRaises(ValueError):
            self.act(**dict(self.job,idle_review='true'))
        self.stop='stop'
        self.answer='Task: compute\nPlan: fees\nAsk: Which? | Assume: Use net.'
        row=self.act(**dict(self.job,op='prepare',draft_ahead=True,check_task=True))
        self.answer=WRONG
        job=dict(self.job,op='draft',ticket=row['ticket'],check_task=True)
        self.act(**job)
        self.assertIsNone(self.chat.idle.turn)
        row=self.act(**dict(job,op='confirm',detail='Use gross.'))
        self.assertIn('Use gross.',self.chat.idle.turn.question)
        self.assertNotIn('Use net.',self.chat.idle.turn.question)
        self.assertEqual(self.check(row['idle_id'])['state'],'finding')

    def test_evidence_and_explicit_repair(self):
        row=self.act(**self.job)
        key=row['idle_id']
        job=self.chat.idle.turn
        self.assertEqual(os.fstat(job.metadata.fileno()).st_mode & 0o777,0o600)
        job.metadata.seek(0)
        self.assertNotIn('fee',job.metadata.read())
        self.assertEqual(self.act(op='idle_check',idle_id=key)['state'],'queued')
        self.assertEqual(self.check('wrong')['state'],'expired')
        finding=self.check(key)['finding']
        self.assertIn('fee(3)',finding['evidence'])
        self.assertEqual(len(self.prompts),2)
        self.assertIn('STAGE: PROBE',self.prompts[-1])
        self.assertNotIn('finding',str(self.chat.state()))
        self.assertEqual(len(self.calls),1)
        self.answer=RIGHT
        data=dict(op='idle_repair',review_id=row['review_id'],idle_id=key)
        for changes in (dict(idle_id='wrong'),dict(evidence='untrusted'),dict(review_id='wrong')):
            with self.assertRaises(ValueError):
                self.act(**dict(data,**changes))
        result=self.act(**data)['reviewed']
        self.assertEqual(result['suggestion'],RIGHT)
        self.assertFalse(result['remaining'])
        self.assertEqual(self.calls[-1]['reasoning_budget_tokens'],512)
        self.assertIn(finding['evidence'],self.calls[-1]['messages'][0]['content'])
        self.assertEqual(self.chat.transcript,[[QUESTION,WRONG]])
        self.assertEqual(self.chat.history[-1]['content'],WRONG)
        self.assertTrue(job.metadata.closed)
        with self.assertRaises(ValueError):
            self.act(**data)
        self.assertEqual(len(self.calls),2)

    def test_recheck_and_inconclusive(self):
        row=self.act(**self.job)
        key=row['idle_id']
        self.check(key)
        self.answer='def fee(n): return 9'
        result=self.act(op='idle_repair',idle_id=key,review_id=row['review_id'])['reviewed']
        self.assertIn('fee(3)',result['remaining']['evidence'])
        self.answer=RIGHT
        self.assertEqual(self.check(self.act(**self.job)['idle_id'])['state'],'inconclusive')
        self.assertIsNone(self.chat.idle.turn)

    def test_source_changes(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,HOME=str(Path(tmp).resolve())):
            root=fixture(Path(tmp).resolve())
            self.chat=server.Chat(root)
            data=dict(self.job,mode='focus',question='calculate_reserve\n'+QUESTION)
            row=self.act(**data)
            key=row['idle_id']
            self.assertTrue(self.chat.idle.turn.files)
            self.assertEqual(self.check(key)['state'],'finding')
            with (root/'inventory.py').open('a') as file:
                file.write('# changed\n')
            with self.assertRaises(ValueError):
                self.act(op='idle_repair',idle_id=key,review_id=row['review_id'])
            row=self.act(**data)
            (root/'inventory.py').unlink()
            self.assertNotIn('finding',self.check(row['idle_id']))
            self.assertEqual(len(self.calls),2)

    def test_followup_one_second_before_scan(self):
        key=self.act(**self.job)['idle_id']
        created=self.chat.idle.turn.created
        with patch.object(idle_review.idle_checks,'inspect_answer') as scan:
            with patch.object(idle_review.time,'monotonic',return_value=created+2):
                self.assertEqual(self.act(op='idle_check',idle_id=key)['state'],'queued')
                self.act(**dict(self.job,question='Another task',idle_review=False))
            with patch.object(idle_review.time,'monotonic',return_value=created+3):
                self.assertEqual(self.act(op='idle_check',idle_id=key)['state'],'expired')
            scan.assert_not_called()
        self.assertEqual(len(self.calls),2)

    def test_stale(self):
        key=self.act(**self.job)['idle_id']
        with patch.object(idle_review,'TTL',0):
            self.assertEqual(self.check(key)['state'],'expired')
        for action in ('reset','preview','send','idle_stop'):
            key=self.act(**self.job)['idle_id']
            self.act(**dict({} if action=='idle_stop' else self.job,op=action,idle_id=key))
            self.assertEqual(self.check(key)['state'],'expired')
        self.assertIsNone(self.chat.idle.turn)

    def test_blocked_inspection_never_locks_out_http(self):
        with server.serve(None) as http,patch.object(idle_review,'QUIET',0):
            threading.Thread(target=http.serve_forever,daemon=True).start()
            def post(data):
                req=urllib.request.Request(http.origin+'/api',json.dumps(data).encode(),
                     {'Origin':http.origin,'X-Session':http.key,'Content-Type':'application/json'})
                with urllib.request.urlopen(req,timeout=3) as response:
                    return [json.loads(line) for line in response]
            try:
                for length in (40,12000):
                    for pair in range(3):
                        def foreground():
                            start=time.monotonic()
                            events=post(dict(self.job,question='q'*length,idle_review=False))
                            elapsed=time.monotonic()-start
                            self.assertTrue(any('delta' in e for e in events))
                            return elapsed
                        def baseline():
                            post(dict(op='reset'))
                            post(dict(self.job,idle_review=False))
                            return foreground()
                        if pair%2==0:
                            control=baseline()
                        post(dict(op='reset'))
                        key=post(self.job)[-1]['idle_id']
                        entered,resume=threading.Event(),threading.Event()
                        observed=[]
                        def slow(*a):
                            entered.set()
                            resume.wait(4)
                            return {'title':'stale'}
                        def inspect():
                            observed.extend(post(dict(op='idle_check',idle_id=key)))
                        with patch.object(idle_review.idle_checks,'inspect_answer',side_effect=slow):
                            worker=threading.Thread(target=inspect)
                            worker.start()
                            try:
                                self.assertTrue(entered.wait(2))
                                interrupted=foreground()
                                self.assertLess(interrupted,1)
                            finally:
                                resume.set()
                                worker.join(3)
                        self.assertEqual(observed,[dict(state='expired')])
                        if pair%2:
                            control=baseline()
                        self.assertLessEqual(interrupted-control,1)
                        if os.environ.get('QWEN4_IDLE_FIXTURE_METRICS')=='1':
                            print(json.dumps(dict(chars=length,pair=pair+1,control_s=round(control,5),
                                                  interrupted_s=round(interrupted,5))))
            finally:
                http.chat.idle.cancel()
                http.shutdown()
