import io
import json
import unittest
from unittest.mock import patch

from quality.decomp45 import solve

TASK = 'def tally(xs):\nReturn the number of entries.'
PLAN = 'Count entries including duplicates.'
ANSWER = 'def tally(xs):\n    return len(xs)'


def stream(reply, finish='stop', thought='hidden'):
    event = dict(choices=[dict(delta=dict(content=reply, reasoning_content=thought),
                               finish_reason=finish)])
    return f'data: {json.dumps(event)}\n\ndata: [DONE]\n\n'


class Solve(unittest.TestCase):
    def run_cli(self, task=TASK, plan=None, answer=None, busy=False, size=10, status=200, flags=()):
        idle = '[{"is_processing":false,"n_ctx":32768}]'
        replies = iter([idle, '{"tokens":[]}', plan or stream(PLAN),
                        idle.replace('false','true') if busy else idle,
                        json.dumps(dict(tokens=[0]*size)), answer or stream(ANSWER)])

        def respond():
            response = io.BytesIO(next(replies).encode())
            response.status = status
            return response

        with patch('chat.review_transport.HTTPConnection') as http, \
                patch('sys.stdin', io.StringIO(task)), patch('sys.argv', ['solve',*flags]), \
                patch('sys.stdout', io.StringIO()) as out, patch('sys.stderr', io.StringIO()) as err:
            conn = http.return_value
            conn.getresponse.side_effect = respond
            code = 0
            try:
                solve.main()
            except SystemExit as exc:
                code = exc.code
            for call in http.call_args_list:
                self.assertEqual(call.args, ('127.0.0.1', 8094))
            calls = conn.request.call_args_list
        self.assertNotIn('hidden', out.getvalue()+err.getvalue())
        return code, out.getvalue(), err.getvalue(), calls

    def test_matched_workflow(self):
        code, out, err, calls = self.run_cli()
        self.assertEqual((code, out, err), (0, ANSWER+'\n', PLAN+'\n'))
        self.assertEqual([c.args[1] for c in calls], ['/slots','/tokenize','/v1/chat/completions']*2)
        original = solve.RULES+TASK
        for call, text, limit in [(calls[2], solve.planning(original), 1024),
                                  (calls[5], solve.implementation(original, PLAN), 3072)]:
            body = json.loads(call.args[2])
            self.assertEqual(body['messages'], [dict(role='user', content=text)])
            self.assertEqual(body['max_tokens'], limit)
            self.assertEqual(body['reasoning_budget_tokens'], 512)
            self.assertFalse(body['cache_prompt'])

    def test_correction(self):
        data = dict(task=TASK, implementation='def tally(xs): return 0', examples=[[[[1,2]],2]])
        code,out,err,calls = self.run_cli(json.dumps(data),plan=stream(ANSWER),flags=['--correct'])
        self.assertEqual((code,out,err,len(calls)),(0,ANSWER+'\n','',3))
        body = json.loads(calls[-1].args[2])
        self.assertEqual(body['reasoning_budget_tokens'],1024)
        self.assertIn(json.dumps(data['examples']),body['messages'][0]['content'])
        for change in [dict(task=''),dict(examples=[]),dict(examples=[[[0], True]]),
                       dict(examples=data['examples']*3),dict(implementation=None)]:
            code,out,err,calls = self.run_cli(json.dumps(data|change),flags=['--correct'])
            self.assertEqual((code,out,calls),(2,'',[]))

    def test_no_retry_or_partial_answer(self):
        for options, count in [({'task':''}, 0), ({'task':'no signature'}, 0), ({'status':307}, 1),
                               ({'plan':stream(PLAN, 'length')}, 3),
                               ({'plan':stream('a'*1401)}, 3),
                               ({'plan':stream('bad\x1bplan')}, 3),
                               ({'plan':stream(PLAN, thought='')}, 3),
                               ({'busy':True}, 4), ({'size':30000}, 5),
                               ({'answer':stream('')}, 6),
                               ({'answer':stream(ANSWER, 'length')}, 6)]:
            with self.subTest(options=options):
                code, out, _, calls = self.run_cli(**options)
                self.assertNotEqual(code, 0)
                self.assertEqual(out, '')
                self.assertEqual(len(calls), count)
