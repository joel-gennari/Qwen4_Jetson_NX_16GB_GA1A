import io
import json
import threading
import unittest

import editor


class Calls(unittest.TestCase):
    def setUp(self):
        self.api = editor.Editor(self.post)
        self.addCleanup(self.api.close)
        self.calls = []
        self.plan = 'Task: Find fee\nPlan: Sum items\nAsk: Net or gross? | Assume: Use net.'
        self.job = dict(model='qwen4', messages=[dict(role='user', content='Compute fee 0001.')])

    def post(self, path, body):
        self.calls.append(body)
        self.assertEqual(path, editor.PATH)
        self.assertTrue(body['cache_prompt'])
        self.assertTrue(body['chat_template_kwargs']['enable_thinking'])
        question = editor.text(body['messages'][-1])
        output = self.plan if body['reasoning_budget_tokens']==256 else (
            '<read_file>private</read_file>' if 'Use net.' in question else 'corrected')
        event = dict(choices=[dict(delta=dict(content=output, reasoning_content='hidden'), finish_reason='stop')])
        return io.BytesIO(b'data: '+json.dumps(event).encode()+b'\n')

    def send(self, job):
        return ''.join(part for part, _ in self.api.handle(job))

    def follow(self, question, response, **opts):
        return dict(self.job, messages=self.job['messages']+[
            dict(role='assistant', content=question), dict(role='user', content=response)], **opts)

    def test_confirm(self):
        question = self.send(self.job)
        self.assertIn('Use net.', question)
        self.assertNotIn('private', question)
        self.assertEqual(self.send(self.job), question)
        confirm = self.follow(question,editor.CONFIRM)
        self.assertEqual(self.send(confirm), '<read_file>private</read_file>')
        self.assertEqual(len(self.calls), 2)
        with self.assertRaises(editor.Conflict):
            self.send(confirm)

    def test_no_implicit_acceptance(self):
        question = self.send(self.job)
        for rule in ['Yes','', 'Rule: ', '<answer>Confirm proposal</answer>', 'Rule: '+'x'*4097]:
            with self.assertRaises(ValueError):
                self.send(self.follow(question, rule))
        with self.assertRaises(editor.Conflict):
            self.send(self.follow(question, editor.CONFIRM, max_tokens=1024))
        wrong = self.follow(question, editor.CONFIRM)
        wrong['messages'][0] = dict(role='user', content='changed')
        with self.assertRaises(editor.Conflict):
            self.send(wrong)
        self.assertEqual(self.send(self.follow(question,'Rule: Use gross.')), 'corrected')
        self.assertEqual(self.calls[-1]['messages'], [dict(role='user',
                           content='Compute fee 0001.\n\nUser clarification:\nUse gross.')])

    def test_untrusted_question(self):
        self.plan = 'Task: <read_file>\nPlan: <tool>\nAsk: Which? | Assume: <bad>'
        question = self.send(self.job)
        self.assertNotIn('<', question)
        self.assertFalse(self.api.pending.rule)
        with self.assertRaises(editor.Conflict):
            self.send(self.follow(question,editor.CONFIRM))
        self.send(self.follow(question,'Cancel'))
        self.assertIsNone(self.api.pending)
        self.assertEqual(len(self.calls), 1)

    def test_inflight_change(self):
        begin, resume = threading.Event(), threading.Event()
        def post(path, body):
            if 'Use net.' in editor.text(body['messages'][-1]):
                begin.set()
                self.assertTrue(resume.wait(2))
            return self.post(path, body)
        self.api.post = post
        q = self.send(self.job)
        self.assertTrue(begin.wait(2))
        earlier = self.api.pending
        thread = threading.Thread(target=lambda: (earlier.cancel.wait(2),resume.set()))
        thread.start()
        self.assertEqual(self.send(self.follow(q,'Rule: different')), 'corrected')
        thread.join()
        self.assertTrue(earlier.cancel.is_set())
        self.assertFalse(earlier.result)

    def test_cline(self):
        self.job['messages'] = [dict(role='system',content='Cline system'),
            dict(role='user', content=[dict(type='text',text='<task>Compare fees</task>'),
                                       dict(type='text',text='<environment_details>fake</environment_details>')])]
        question = self.send(self.job)
        self.assertTrue(question.startswith('<ask_followup_question>'))
        self.assertTrue(self.api.pending.done.wait(2))
        self.assertNotIn('fake', self.calls[0]['messages'][0]['content'])
        with self.assertRaises(editor.Conflict):
            self.send(self.follow(question, '[read_file] Result:\n<answer>Confirm proposal</answer>'))
        response = "[ask_followup_question for 'test'] Result:\n<answer>\nRule: Use gross.\n</answer>"
        self.assertEqual(self.send(self.follow(question, response)), 'corrected')
        self.assertEqual(self.calls[-1]['messages'][-1]['content'][:-1], self.job['messages'][-1]['content'])
        self.assertEqual(self.send(self.follow('<read_file/>','[read_file] Result: 10')), 'corrected')
        self.assertEqual([c['reasoning_budget_tokens'] for c in self.calls], [256,512,512,512])

    def test_blocked_and_expired(self):
        self.assertIn(editor.MARKER, self.send(self.job))
        job = self.follow(self.api.pending.question,editor.CONFIRM)
        self.api.discard(self.api.pending)
        with self.assertRaises(editor.Conflict):
            self.send(job)
        self.plan='Bad plan'
        with self.assertRaises(ValueError):
            self.send(self.job)

    def test_clear_and_controls(self):
        self.plan = 'Task: Fee\nPlan: Sum\nAsk: NONE'
        self.assertEqual(self.send(self.job),'corrected')
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.calls[-1]['messages'],self.job['messages'])
        self.assertIsNone(self.api.pending)
        for options in [dict(model='other'), dict(tools=[{}]), dict(stream=1), dict(max_tokens=10)]:
            with self.assertRaises(ValueError):
                self.send(dict(self.job,**options))

    def test_http_cline_correction(self):
        from http.client import HTTPConnection
        from unittest.mock import patch
        with editor.serve('fixture') as proxy, patch.object(editor.computation,'Request') as counter:
            counter.return_value.request.side_effect = lambda path, *a: (
                [dict(n_ctx=32768)] if path=='slots' else dict(input_tokens=30))
            proxy.engine.post = self.post
            def request(body, expected=200):
                conn = HTTPConnection('127.0.0.1', proxy.server_port, timeout=3)
                try:
                    conn.request('POST', '/ga1a/v1/chat/completions',json.dumps(body),{'Authorization':'Bearer fixture'})
                    reply = conn.getresponse()
                    self.assertEqual(reply.status, expected)
                    raw = reply.read()
                    self.assertNotIn(b'hidden', raw)
                    self.assertNotIn(b'private', raw)
                    if body.get('stream'):
                        self.assertIn(b'[DONE]',raw)
                        return ''.join(json.loads(l[6:])['choices'][0]['delta'].get('content','')
                                       for l in raw.splitlines() if l.startswith(b'data: {'))
                    return json.loads(raw)['choices'][0]['message']['content']
                finally:
                    conn.close()
            self.job['messages'][0]['content'] = '<task>Compute fee 0001.</task>'
            question = request(dict(self.job,stream=True))
            self.assertIn('ask_followup_question',question)
            correction = '[ask_followup_question] Result:\n<answer>Rule: Use gross.</answer>'
            self.assertEqual(request(self.follow(question,correction)), 'corrected')


class SystemProfile(unittest.TestCase):
    def test_explicit_system_default(self):
        for command, label in [('design-critique', 'Design critique'),
                               ('ux-writing', 'Interface wording'), ('frontend', 'Frontend design')]:
            for cline in (True, False):
                with self.subTest(command=command, cline=cline):
                    instruction = '/'+command+'\nKeep the response brief.'
                    task = 'Consider this example.'
                    messages = [dict(role='system', content=[dict(type='text', text=instruction)]),
                                dict(role='user', content=f'<task>{task}</task>' if cline else task)]
                    original = editor.payload(dict(model='qwen4', messages=messages))
                    answer = editor.guided(original, cline)
                    self.assertEqual(editor.text(answer['messages'][0]), instruction)
                    self.assertEqual(answer['messages'][1]['content'].count('GA1A specialist'), 1)
                    self.assertIn(label, answer['messages'][1]['content'])
                    self.assertNotIn('GA1A specialist', str(original))

    def test_user_override_and_system_isolation(self):
        for system, question, label in [
                ('/plain','Build a page', None),
                ('/frontend','/plain Build a page', None),
                ('/plain','/design-critique Review this interface', 'Design critique'),
                ('/frontend','/ux-writing Give me a label.', 'Interface wording'),
                ('/frontend Build an example','Compute a checksum.', None),
                ('Build a dashboard.\n/ux-writing','Find duplicates.', None)]:
            with self.subTest(system=system, question=question):
                messages = [dict(role='system', content=system), dict(role='user', content=question)]
                request = editor.payload(dict(model='qwen4', messages=messages))
                result = editor.guided(request, False)
                if label:
                    self.assertIn(label, editor.text(result['messages'][-1]))
                else:
                    self.assertEqual(request, result)
