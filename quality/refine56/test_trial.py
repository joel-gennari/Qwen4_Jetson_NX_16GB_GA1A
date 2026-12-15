import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from quality.refine56 import client
from quality.switch55.test_client import Server


class Synthetic(Server):
    def chat(self, body):
        msgs = body['messages']
        query = msgs[-1]['content']
        self.payloads.append(dict(body, messages=list(msgs)))
        if query.startswith('Which prior evidence'):
            self.assert_compact(query)
            answer = 1 if 'Request: Give LOW' in query else 2 if 'Request: How many trays of each' in query else 0
        else:
            case, i = divmod(self.step, 14)
            self.step += 1
            answer = client.prompts(case, lambda *args: '')[0][i % 7][1]
        ids = self.tokenize(self.render(msgs))
        cached = len(self.tokens) if body['cache_prompt'] and ids[:len(self.tokens)] == self.tokens else 0
        self.tokens = ids
        self.record('qwen4_route=coding')
        one = body['max_tokens'] == 1
        timing = dict(prompt_ms=7,predicted_ms=5,prompt_n=len(ids)-cached,cache_n=cached,
                      predicted_n=1 if one else 8)
        event = dict(choices=[dict(delta=dict(content=json.dumps(answer)),
                     finish_reason='length' if one else 'stop')],timings=timing)
        return io.BytesIO(b'data: '+json.dumps(event).encode()+b'\ndata: [DONE]\n')

    def assert_compact(self, text):
        if 'metric_' in text or len(text)>2000:
            raise AssertionError('router received full history')


class TrialTests(unittest.TestCase):
    def test_smoke(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            server = Synthetic(root,None)
            lab = client.Trial(root,server)
            lab.run(True)
            self.assertTrue(lab.report['ok'])
            self.assertEqual(len(server.payloads),17)
            model,local = lab.report['runs']
            self.assertEqual(local['steps']['follow']['calls'][0]['reused'],
                             len(server.tokenize(server.render(server.payloads[-5]['messages']))))
            self.assertEqual(model['steps']['main_return']['choice'],'main')
            self.assertTrue(all(step['grade']=='pass' for step in model['steps'].values()))
            self.assertEqual(len(server.payloads[4]['messages']),3)
            self.assertEqual(len(server.payloads[9]['messages']),13)
            self.assertNotIn('metric_',json.dumps(lab.report))


class SafetyTests(unittest.TestCase):
    def test_safe_routes(self):
        history = [dict(role='user',content='Release 6'), dict(role='assistant',content='OK'),
                   dict(role='user',content='Which one?')]
        known = {'main': (0, ('Release 6',))}
        def never(_):
            self.fail('invalid input reached the model')
        for record in ({}, {'main':(0,('obsolete',))}, {'main':(3,('missing',))}):
            self.assertEqual(client.select(history, record, never), (history,'fallback'))
        self.assertEqual(client.select(history, known, never, stale=True), (history,'fallback'))
        self.assertEqual(client.select(history, known, never, ambiguous=True), (history,'ask'))
        for vote, expected in [('2','fallback'),('6','fallback'),('3','both'),('4','ask')]:
            self.assertEqual(client.select(history, known, lambda _: vote), (history,expected))
        self.assertEqual(client.select(history, known, lambda _: '0'), (history[-1:],'none'))

    def test_reference_repairs(self):
        from quality.refine56 import tasks
        keys = [[4,5],[6,-1],[1,5],[-5,67],[7,20],[6,9],[6,-9],[8,12],[7,11]]
        self.assertEqual(len(keys),len(tasks.REPAIRS))
        for task, key in zip(tasks.REPAIRS,keys):
            self.assertEqual(tasks.grade(task,json.dumps(key),'stop'),'pass',task[0])
            self.assertNotEqual(tasks.grade(task,json.dumps([key[0],key[1]+1]),'stop'),'pass')
            self.assertEqual(tasks.grade(task,'[true,2]','stop'),'format')
            self.assertEqual(tasks.grade(task,json.dumps(key),'length'),'cutoff')

    def test_balanced_orders(self):
        from quality.refine56 import tasks
        class Mock:
            def call(self, messages, limit, calls):
                calls.append(dict(finish='stop'))
                return 'Interpretation' if limit==128 else '[4,5]'
            def turn(self,*args):
                return {}, []
        result = tasks.evaluate(Mock())
        self.assertEqual(len(result['pairs']),24)
        self.assertEqual(len(result['repairs']),27)
        self.assertEqual(sum(len(r['calls']) for r in result['repairs']),45)
