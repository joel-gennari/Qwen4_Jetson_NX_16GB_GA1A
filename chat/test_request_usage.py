"""Boundary, stop and privacy checks using only a scripted loopback provider."""
from copy import deepcopy
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time
import unittest
from unittest.mock import patch

import editor
import request_usage
from test_shared_work import TASK, PLAN, HELPER


def user(text):
    return dict(role='user', content=text)


def assistant(text):
    return dict(role='assistant', content=text)


def task(cline, prompt='Check saffron.'):
    return dict(model='qwen4', messages=[user('<task>'+prompt+'</task>' if cline else prompt)],
                stream=cline)


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, data):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def do_GET(self):
        if self.path != '/slots':
            return self.send_error(404)
        self.send([dict(n_ctx=self.server.capacity, is_processing=False)])

    def do_POST(self):
        model = self.server
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        limit = body['max_tokens']
        if self.path == '/'+editor.PATH+'/input_tokens' and body['stream'] is False:
            model.measured.append(body)
            return self.send(dict(input_tokens=model.count(body)))
        if self.path != '/'+editor.PATH or body['stream'] is not True:
            return self.send_error(400)
        model.requests.append(body)
        reply = model.replies.get(limit, 'untold')
        delta = dict(content=reply)
        if body.get('reasoning_budget_tokens'):
            delta['reasoning_content'] = 'suppressed'
        stop = model.stops.get(limit, 'stop')
        rows = [dict(choices=[dict(delta=delta, finish_reason=stop)])]
        rows += [dict(choices=[], **model.metrics)]
        self.send_response(200)
        self.end_headers()
        for row in rows:
            self.wfile.write(b'data: '+json.dumps(row).encode()+b'\n\n')
        self.wfile.write(b'data: [DONE]\n\n')


class Accounting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = ThreadingHTTPServer(('127.0.0.1',0), Provider)
        threading.Thread(target=cls.model.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.model.server_close)
        cls.addClassCleanup(cls.model.shutdown)

    def setUp(self):
        self.model.capacity = 32768
        self.model.measured = []
        self.model.requests = []
        self.model.count = lambda body: 11000
        self.model.stops = {}
        self.model.replies = {768:'Task: Check\nPlan: Inspect\nAsk: NONE'}
        self.model.metrics = dict(timings=dict(prompt_n=1000,cache_n=10000,predicted_n=55))
        self.bridge = self.enterContext(editor.serve('fixture',model_port=self.model.server_port,idle=False))
        self.engine = self.bridge.engine

    def http(self, body=None, expected=200, key='fixture'):
        conn = HTTPConnection('127.0.0.1', self.bridge.server_port,timeout=3)
        try:
            conn.request('GET' if body is None else 'POST',editor.BASE+(
                '/usage' if body is None else '/chat/completions'),
                None if body is None else json.dumps(body),{'Authorization':'Bearer '+key})
            response = conn.getresponse()
            raw = response.read()
            self.assertEqual(response.status, expected, raw[:120])
            self.assertEqual(response.getheader('Cache-Control'),'no-store')
            if response.getheader('Content-Type') == 'text/event-stream':
                rows = [json.loads(s[6:]) for s in raw.splitlines() if s.startswith(b'data: {')]
                return dict(id=rows[0]['id'], answer=''.join(
                    r['choices'][0]['delta'].get('content','') for r in rows if 'choices' in r))
            data = json.loads(raw)
            if 'choices' in data:
                data['answer'] = data['choices'][0]['message']['content']
            return data
        finally:
            conn.close()

    def recent(self):
        rows = self.http()['requests']
        for word in ('saffron','untold','suppressed','fixture','gross','area.py'):
            self.assertNotIn(word,json.dumps(rows))
        return rows[0]

    def test_pair_proposal_and_both_results(self):
        for stream in (True, False):
            self.model.requests.clear()
            body = task(True,'/read-pair src/one.py tests/two.py Compare the default settings.')
            body['stream'] = stream
            first = body['messages'][0]
            first['content'] = [dict(type='text',text=first['content']),
                                dict(type='text',text='<environment_details>other.py</environment_details>')]
            proposal = self.http(body)['answer']
            self.assertFalse(self.model.requests)
            self.assertEqual(proposal, '<read_file><path>src/one.py</path></read_file>\n'
                                       '<read_file><path>tests/two.py</path></read_file>')
            self.assertEqual(self.recent()['status'],'tool_requested')
            self.assertFalse(self.recent()['steps'])
            body['messages'] += [assistant(proposal),user('[read_file] Result: saffron\n'
                                                          '[read_file] Result: second')]
            self.model.count = lambda _: 29697
            self.http(body, 413)
            self.assertFalse(self.model.requests)
            self.model.count = lambda _: 29696
            self.assertEqual(self.http(body)['answer'], 'untold')
            self.assertEqual(len(self.model.requests),1)
            self.assertEqual(self.model.requests[-1]['messages'],body['messages'])
            self.assertEqual(self.recent()['status'],'stop')

    def test_pair_only_on_fresh_explicit_input(self):
        text = '/read-pair a.py b.py Compare both.'
        for item in ('', 'a.py', 'a.py b.py', 'a.py A.py Compare.', '../a b Compare.',
                     'dir/../a b Compare.', '/abs b Compare.', 'a .env Compare.',
                     'a b</path> Compare.', 'a b&x Compare.', 'a '+('b'*161)+' Compare.'):
            self.http(task(True, '/read-pair '+item), 400)
        self.assertFalse(self.model.requests)
        for messages in ([user(text)], [user('Normal task. '+text)],
                         [user('<task>Inspect.</task>'+text)],
                         [user('prior'),assistant('done'),user('<task>'+text+'</task>')],
                         [user([dict(type='text',text='Info'),dict(type='text',text='<task>'+text+'</task>')])]):
            self.assertIsNone(editor.paired_reads(messages))
        self.model.count = lambda _: 29697
        self.http(task(True, text),413)
        self.assertFalse(self.model.requests)
        self.model.count = lambda _: 1000
        self.model.replies[768] = 'Task: Compare\nPlan: Check\nAsk: Which setting?'
        answer = self.http(task(True, 'Which setting?'))['answer']
        self.http(task(True, text),409)
        self.assertIn('ask_followup_question',answer)
        self.assertNotIn('read_file',answer)

    def test_names_alone_do_not_request_reads(self):
        for request in (
            "Read routing.py. Read engine.py only if the import requires it.",
            "Inspect routing.py and leave engine.py private.",
            "Rename routing.py to engine.py in the following description.",
            "I already pasted routing.py and engine.py. Use only that text.",
        ):
            with self.subTest(request=request):
                self.assertIsNone(editor.paired_reads(task(True, request)['messages']))

    def test_denied_pair_result_stays_with_client(self):
        body = task(True, '/read-pair a.py b.py Compare their default values.')
        proposal = self.http(body)['answer']
        body['messages'] += [assistant(proposal),
                             user('[read_file] Result: first-default\n[read_file] Result: Access denied')]
        self.http(body)
        self.assertEqual(len(self.model.requests), 1)
        self.assertEqual(self.model.requests[0]['messages'], body['messages'])
        self.assertNotIn('first-default', json.dumps(self.http()['requests']))

    def test_rendered_boundaries_and_mismatched_client_window(self):
        self.http(None,401,'wrong')
        for cline in (False,True):
            body = task(cline,'Find the shortest path.')
            body['context_window'] = 131072
            original = deepcopy(body)
            for size in (29695,29696,29697):
                self.model.requests.clear()
                self.model.measured.clear()
                self.model.count = lambda b: size if b['max_tokens']==3072 else 35
                reply = self.http(body, 413 if size>29696 else 200)
                self.assertEqual(body,original)
                row = self.recent()
                self.assertEqual(row['client'], 'cline' if cline else 'api')
                last = row['steps'][-1]
                self.assertEqual((last['input_tokens'],last['context_window']), (size,32768))
                self.assertEqual(last['remaining_tokens'],max(0,29696-size))
                self.assertIn('GA1A specialist guidance',json.dumps(self.model.measured[0]))
                if size>29696:
                    self.assertEqual(row['status'],'context_overflow')
                    self.assertIn('symbol or line range',reply['error']['message'])
                    self.assertFalse(self.model.requests)
                    continue
                self.assertEqual(row['id'],reply['id'])
                self.assertEqual([s['phase'] for s in row['steps']],['planner','answer'])
                for generated in self.model.requests:
                    self.assertIn(dict(generated,stream=False),self.model.measured)
                self.assertEqual((last['prompt_tokens'],last['completion_tokens'],last['cached_tokens']),
                                 (11000,55,10000))
                self.assertEqual(last['remaining_after_tokens'],21713)
                self.assertEqual(last['thinking_tokens'],512)
                self.assertEqual(last['max_output_tokens'],3072)

    def test_tool_result_overflow_and_wide_readmission(self):
        body = task(True)
        self.model.replies[3072] = '<read_file><path>area.py</path></read_file>'
        answer = self.http(body)['answer']
        self.assertEqual(self.recent()['status'],'tool_requested')
        self.model.requests.clear()
        body['messages'] += [assistant(answer), user('[read_file] Result: saffron')]
        self.model.count = lambda _: 30000
        self.http(body,413)
        self.assertEqual(self.recent()['steps'][0]['over_by_tokens'],304)
        self.assertFalse(self.model.requests)
        self.model.capacity = 49152
        self.http(body)
        self.assertEqual(self.recent()['steps'][0]['remaining_tokens'],16080)
        self.assertEqual(self.model.requests[0]['messages'],body['messages'])

    def test_planner_overflow_and_cutoff(self):
        for cline in (False,True):
            self.model.requests.clear()
            self.model.count = lambda b: 32001 if b['max_tokens']==768 else 11000
            self.http(task(cline),413)
            self.assertFalse(self.model.requests)
            step, = self.recent()['steps']
            self.assertEqual((step['phase'],step['over_by_tokens']),('planner',1))
            self.model.count = lambda b: 32000 if b['max_tokens']==768 else 11000
            self.model.stops = {768:'length'}
            self.http(task(cline),400)
            self.assertEqual(self.recent()['status'],'cutoff')
            self.assertEqual(len(self.model.requests),1)

    def test_busy_pending_stale_and_retry_after_overflow(self):
        for cline in (False,True):
            body = task(cline)
            with self.engine.busy:
                self.http(body,409)
            self.assertEqual(self.recent()['status'],'busy')
            self.model.replies[768] = 'Task: Choose\nPlan: Count\nAsk: Gross or net?'
            question = self.http(body)['answer']
            self.assertEqual(self.recent()['status'],'pending')
            rule = 'Rule: Use gross.'
            follow = dict(body,messages=body['messages']+[assistant(question),
                          user('<answer>'+rule+'</answer>' if cline else rule)])
            self.model.count = lambda _: 30000
            self.http(follow,413)
            self.assertEqual(self.recent()['status'],'context_overflow')
            self.assertIsNotNone(self.engine.pending)
            self.model.count = lambda _: 11000
            self.http(follow)
            self.assertIn('saffron', json.dumps(self.model.requests[-1]))
            self.assertIn('Use gross.', json.dumps(self.model.requests[-1]))
            self.http(follow,409)
            self.assertEqual(self.recent()['status'],'stale_decision')

    def test_private_component_draft_and_reuse(self):
        self.model.replies.update({768:PLAN,384:HELPER})
        body = task(False,TASK)
        question = self.http(body)['answer']
        self.assertTrue(self.engine.pending.done.wait(2))
        self.assertEqual([s['phase'] for s in self.recent()['steps']],['planner','component','draft'])
        self.assertNotIn('untold',question)
        body['messages'] += [assistant(question),user(editor.CONFIRM)]
        self.assertEqual(self.http(body)['answer'],'untold')
        self.assertEqual(self.recent()['status'],'reused_draft')
        self.assertEqual(len(self.model.requests),3)

    def test_review_overflow_after_delivery(self):
        self.engine.review.enabled = True
        self.model.replies[3072] = '<attempt_completion><result>untold</result></attempt_completion>'
        self.model.count = lambda b: 30209 if b['max_tokens']==2560 else 11000
        with patch.object(editor.cline_review,'QUIET',.01):
            self.http(task(True))
            end = time.monotonic()+2
            while len(self.recent()['steps']) < 3 and time.monotonic()<end:
                time.sleep(.02)
        row = self.recent()
        self.assertEqual(row['status'],'stop')
        last = row['steps'][-1]
        self.assertEqual((last['phase'],last['status']),('review','context_overflow'))
        self.assertEqual(len(self.model.requests),2)

    def test_invalid_preflight_and_absent_actuals(self):
        for count in (False,0,None,'saffron'):
            self.model.count = lambda _: count
            self.http(task(False),502)
            self.assertEqual(self.recent()['status'],'count_failed')
        self.assertFalse(self.model.requests)
        self.model.count = lambda _: 300
        self.model.metrics = dict(usage=dict(prompt_tokens='saffron',completion_tokens=True))
        self.http(task(False))
        last = self.recent()['steps'][-1]
        self.assertIsNone(last['prompt_tokens'])
        self.assertIsNone(last['completion_tokens'])

    def test_design_actual_usage_cutoffs_and_interruption(self):
        self.model.metrics = dict(usage=dict(prompt_tokens=62,completion_tokens=31))
        self.model.replies[12]='A'
        self.http(task(False,'/auto-design Improve the navigation.'))
        row = self.recent()
        self.assertEqual([s['phase'] for s in row['steps']],['design','design','planner','answer'])
        for cline in (False,True):
            self.model.stops = {3072:'length'}
            self.http(task(cline))
            row = self.recent()
            self.assertEqual(row['status'],'cutoff')
            last = row['steps'][-1]
            self.assertEqual((last['prompt_tokens'],last['completion_tokens']),(62,31))
            self.model.stops = {3072:None}
            self.http(task(cline),200 if cline else 502)
            self.assertEqual(self.recent()['status'],'interrupted')

    def test_timeout_and_unavailable(self):
        for error,status,code in ((TimeoutError(),'timeout',504),(ConnectionRefusedError(),'error',502)):
            with patch.object(self.engine, 'post', side_effect=error):
                self.http(task(False),code)
            self.assertEqual(self.recent()['status'],status)
            self.assertEqual(self.recent()['steps'][0]['status'],status)


class Retention(unittest.TestCase):
    def test_expiry_and_bound(self):
        history = request_usage.History()
        with patch.object(request_usage.time,'monotonic',return_value=0):
            for _ in range(17):
                history.start(None)
            self.assertEqual(len(history.recent()),16)
        with patch.object(request_usage.time,'monotonic',return_value=600):
            self.assertEqual(history.recent(),[])
