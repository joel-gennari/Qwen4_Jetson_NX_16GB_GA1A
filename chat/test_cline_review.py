"""Cline XML lifecycle with a disposable model, no real project or Jetson."""
from http.client import HTTPConnection
import io
import json
import threading
import time
import unittest
from unittest.mock import patch

import cline_review
import editor


TASK = '<task>Implement fee(n).\nassert fee(3) == 7</task>\n<environment_details>private</environment_details>'
ANSWER = 'def fee(n): return n*2'
FINAL = '<attempt_completion>\n<result>\n'+ANSWER+'\n</result>\n</attempt_completion>'
JOB = dict(model='qwen4',messages=[dict(role='user',content=TASK)])


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.editor = editor.Editor(None)
        self.addCleanup(self.editor.close)
        self.review = self.editor.review

    def test_progress_is_not_reviewed(self):
        def reply(extra):
            return FINAL.replace('</attempt_completion>', extra+'</attempt_completion>')
        progress = '<task_progress>- [x] Read the file</task_progress>'
        self.assertEqual(cline_review.result(reply(progress)), ANSWER)
        for bad in [progress+progress,progress[:-2],progress.replace('Read','<command/>'),
                    progress.replace('Read','a'*2049)]:
            self.assertIsNone(cline_review.result(reply(bad)))
        self.editor.delivered(JOB, [reply(progress)], 'stop')
        self.assertEqual(self.review.status()['state'], 'queued')

    def test_final_only(self):
        for example in ('',ANSWER,'<read_file>demo</read_file>',
                        '<ask_followup_question>demo</ask_followup_question>',
                        FINAL+FINAL,'<read_file/>\n'+FINAL,FINAL+'\n<execute_command/>',
                        FINAL.replace('</attempt_completion>','<command>example</command></attempt_completion>'),
                        FINAL[:-1],FINAL.replace(ANSWER,'  ')):
            self.editor.delivered(JOB,[example],'stop')
            self.assertEqual(self.review.status()['state'],'waiting')
        self.editor.delivered(JOB,[FINAL],'length')
        self.editor.delivered(dict(messages=[dict(role='user',content='Plain')]),[FINAL],'stop')
        self.assertIsNone(self.review.timer)
        self.editor.delivered(JOB,[FINAL],'stop')
        self.assertEqual(self.review.status()['state'],'queued')
        self.assertEqual(self.review.timer.interval,3)
        self.editor.close()
        self.assertTrue(self.review.closed)
        self.editor.delivered(JOB,[FINAL],'stop')
        self.assertIsNone(self.review.timer)

    def test_question_scope(self):
        messages = [*JOB['messages'],dict(role='assistant',content='<read_file/>'),
                    dict(role='user',content='[read_file] Result: hidden\nassert fee(1)==5')]
        self.assertEqual(editor.review_task(messages),'Implement fee(n).\nassert fee(3) == 7')
        messages += [dict(role='assistant',content=FINAL),dict(role='user',content='Changed my mind')]
        self.assertIsNone(editor.review_task(messages))
        messages.append(dict(role='user',content='<task>Only new task</task>'))
        self.assertEqual(editor.review_task(messages),'Only new task')
        messages += [dict(role='assistant',content='<ask_followup_question>GA1A decision abc</ask_followup_question>'),
                     dict(role='user',content='<answer>Rule: assert fee(3) == 6</answer>')]
        self.assertEqual(editor.review_task(messages),'assert fee(3) == 6')
        messages[-1]['content'] = '<answer>Confirm proposal</answer>'
        self.assertEqual(editor.review_task(messages),'Only new task')

    def test_cancel_and_no_stale_notification(self):
        self.editor.delivered(JOB,[FINAL],'stop')
        waiting = self.review.timer
        with patch.object(editor.shared_work,'inspect',return_value=({'ask':False},None)), \
             patch.object(self.editor,'generate',return_value=[]):
            self.editor.handle(JOB)
        self.assertTrue(waiting.finished.is_set())
        self.assertIsNone(self.review.timer)
        entered, release, warned = threading.Event(),threading.Event(),threading.Event()
        self.review.notify = warned.set
        def blocked(*args):
            entered.set()
            release.wait(3)
            return {'title':'stale'}
        with patch.object(cline_review,'QUIET',0), \
             patch.object(cline_review.idle_checks,'inspect_answer',side_effect=blocked):
            self.editor.delivered(JOB,[FINAL],'stop')
            self.assertTrue(entered.wait(1))
            worker = self.review.timer
            try:
                with patch.object(editor.shared_work,'inspect',return_value=({'ask':False},None)), \
                     patch.object(self.editor,'generate',return_value=[('ok','stop')]):
                    self.assertEqual(self.editor.handle(JOB),[('ok','stop')])
                self.assertFalse(release.is_set())
            finally:
                release.set()
                worker.join(1)
            self.assertFalse(warned.is_set())
            self.assertEqual(self.review.status(),dict(state='waiting',finding=None))

    def test_expiry_and_disable(self):
        with patch.object(cline_review,'QUIET',0):
            ready = threading.Event()
            self.review.notify = ready.set
            self.editor.delivered(JOB,[FINAL],'stop')
            self.assertTrue(ready.wait(1))
            with patch.object(cline_review.time,'monotonic',return_value=self.review.deadline):
                self.assertEqual(self.review.status(),dict(state='waiting',finding=None))
        off = editor.Editor(None,idle=False)
        self.addCleanup(off.close)
        off.delivered(JOB,[FINAL],'stop')
        self.assertEqual(off.review.status(),dict(state='off',finding=None))
        self.assertIsNone(off.review.timer)

    def test_authenticated_status_for_both_response_modes(self):
        for stream in (True,False):
            with self.subTest(stream=stream), editor.serve('fixture') as api, \
                 patch('review_transport.Request.infer',side_effect=['{"concerns":[]}','{"probes":[]}']):
                def request(method,path,headers,body=None,code=200):
                    conn = HTTPConnection('127.0.0.1',api.server_port,timeout=2)
                    try:
                        conn.request(method,path,body,headers)
                        response = conn.getresponse()
                        self.assertEqual(response.status,code)
                        self.assertEqual(response.getheader('Cache-Control'),'no-store')
                        return response.read()
                    finally:
                        conn.close()
                status = editor.PANEL+'/status'
                auth = {'Authorization':'Bearer fixture'}
                read = {'X-Review-Key':api.review_key}
                request('GET',status,auth,code=403)
                request('GET',editor.BASE+'/models',read,code=401)
                page = request('GET',editor.PANEL,{})
                self.assertNotIn(api.review_key.encode(),page)
                self.assertNotIn(b'fixture',page)
                with patch.object(editor.computation,'Request') as counter, \
                     patch.object(api.engine,'generate',return_value=[
                        (FINAL[:12],None),(FINAL[12:],None),('','stop')]), \
                     patch.object(editor.shared_work,'inspect',return_value=({'ask':False},None)), \
                     patch.object(cline_review,'QUIET',.04):
                    counter.return_value.request.side_effect = lambda path, *a: (
                        [dict(n_ctx=32768)] if path=='slots' else dict(input_tokens=30))
                    out = request('POST',editor.BASE+'/chat/completions',auth,json.dumps(dict(JOB,stream=stream)))
                    if stream:
                        self.assertTrue(out.endswith(b'data: [DONE]\n\n'))
                    else:
                        self.assertEqual(json.loads(out)['choices'][0]['message']['content'],FINAL)
                    self.assertNotIn(b'finding',out)
                    deadline = time.monotonic()+1
                    while True:
                        data = json.loads(request('GET',status,read))
                        if data['state']=='finding' or time.monotonic()>deadline:
                            break
                        time.sleep(.01)
                    self.assertEqual(data['state'],'finding')
                    self.assertIn('fee(3)',data['finding']['evidence'])
                    self.assertNotIn('private',json.dumps(data))
                    self.assertNotIn(ANSWER,json.dumps(data))
