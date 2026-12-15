"""Count the actual editor answer envelope, without generation or persistent state."""
from copy import deepcopy
from http.client import HTTPConnection
import json
import unittest
from unittest.mock import Mock, patch

import editor


class Budget(unittest.TestCase):
    def setUp(self):
        self.task = dict(model='qwen4',stream=True,messages=[dict(role='user', content='Find the shortest path.')])
        self.model = Mock()

    def test_boundaries_and_template(self):
        for n,room,over in [(29695,1,0),(29696,0,0),(29697,0,1),(33000,0,3304)]:
            self.model.request.side_effect = [[dict(n_ctx=32768)],dict(input_tokens=n)]
            task = deepcopy(self.task)
            report = editor.context_budget(task,self.model)
            self.assertEqual(report['fits'], not over)
            self.assertEqual(report['over_by_tokens'],over)
            self.assertEqual(report['remaining_tokens'],room)
            self.assertTrue(report['guidance_added'])
            self.assertEqual(task,self.task)
            path, body = self.model.request.call_args.args
            self.assertEqual(path, 'v1/chat/completions/input_tokens')
            self.assertFalse(body['stream'])
            self.assertIn('GA1A specialist guidance', body['messages'][-1]['content'])

    def test_reject_dynamic_or_false_count(self):
        for command in ('/calculate 3 plus 2.', '/auto-design Review the dashboard.'):
            with self.assertRaises(ValueError):
                editor.context_budget(dict(self.task,messages=[dict(role='user',content=command)]),self.model)
        self.model.request.assert_not_called()
        self.model.request.side_effect = [[dict(n_ctx=32768)],dict(input_tokens=True)]
        with self.assertRaises(RuntimeError):
            editor.context_budget(self.task,self.model)

    def test_api_only(self):
        self.model.request.side_effect = [[dict(n_ctx=32768)],dict(input_tokens=8210)]
        with editor.serve('demo', model_port=19000, idle=False) as http, \
                patch.object(editor.computation,'Request',return_value=self.model) as create:
            for key,code in [('other',401),('demo',200)]:
                conn = HTTPConnection('127.0.0.1',http.server_port,timeout=5)
                conn.request('POST',editor.BASE+'/chat/completions/input_tokens',
                             json.dumps(dict(self.task,max_tokens=1024)),{'Authorization':'Bearer '+key})
                response = conn.getresponse()
                self.assertEqual(response.status,code)
                if code==200:
                    data = json.load(response)
                    self.assertEqual(data['remaining_tokens'],23534)
                conn.close()
            create.assert_called_once_with(19000)
            self.assertEqual(self.model.request.call_count,2)

    def test_cline_overflow_before_stream_or_generation(self):
        start = dict(role='user',content='<task>Read one file.</task>')
        data = ' x'*25000
        examples = [[dict(role='user',content=start['content']+data)],
                    [start,dict(role='assistant',content='<read_file/>'),
                     dict(role='user',content='[read_file] Result:'+data)]]
        with editor.serve('demo',idle=False) as http, \
                patch.object(editor.computation,'Request',return_value=self.model):
            http.engine.post = Mock(side_effect=AssertionError('unexpected generation'))
            for messages in examples:
                self.model.request.side_effect = [[dict(n_ctx=32768)],dict(input_tokens=30000)]
                conn = HTTPConnection('127.0.0.1',http.server_port,timeout=5)
                conn.request('POST',editor.BASE+'/chat/completions',
                             json.dumps(dict(self.task,messages=messages)),{'Authorization':'Bearer demo'})
                response = conn.getresponse()
                self.assertEqual(response.status,413)
                self.assertIn('304 fewer input tokens',json.load(response)['error']['message'])
                conn.close()
            http.engine.post.assert_not_called()
            self.model.request.side_effect = [[dict(n_ctx=49152)],dict(input_tokens=30000)]
            turn = http.engine.usage.start(lambda: self.model)
            report = turn.check('answer', dict(self.task,messages=examples[0],max_tokens=3072))
            self.assertEqual(report['remaining_tokens'],16080)
