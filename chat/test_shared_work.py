"""All fixtures are synthetic. No generated source is executed."""
import threading
import unittest
from unittest.mock import patch

import editor
import server
import shared_work as shared
from test_clarification import mock_model, stream

TASK = ('Create core/area.py with area(w, h) returning the rectangle area.\n'
        'Update price.py to charge by area. The orders disagree on net versus gross.')
PLAN = 'Task: Compute charge\nPlan: Use both files. | Shared: core/area.py\nAsk: Net or gross? | Assume: Use net.'
HELPER = 'def area(w, h):\n    return w * h'
SNAPSHOT = ('Trace pkg/run.py\n--- pkg/run.py\nfrom .settings import X\n'
            '--- pkg/settings.py\nX=4\n--- pkg/other.py\nX=1')


class Isolation(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.plan = PLAN
        self.helper = HELPER
        self.chat = server.Chat(None)
        self.job = dict(question=TASK,mode='off',think='short',check_task=True)
        self.events = []
        self.engine = editor.Editor(self.post)
        self.addCleanup(self.engine.close)
        for stub in (patch.object(server,'capacity',return_value=32768),
                     patch.object(server,'post',side_effect=self.post)):
            stub.start()
            self.addCleanup(stub.stop)

    def post(self, path, body):
        if path=='tokenize':
            return mock_model(path,body)
        content = editor.text(body['messages'][-1])
        self.calls.append(content)
        if body.get('reasoning_budget_tokens')==256:
            return stream(self.plan)
        if body['max_tokens']==384:
            return stream(self.helper,thought=False)
        return stream('branch net' if 'Use net.' in content else 'corrected',
                      thought=body['chat_template_kwargs']['enable_thinking'])

    def act(self, op, **kwargs):
        self.chat.action(dict(self.job,op=op,**kwargs),self.events.append)
        return self.events[-1]

    def draft(self):
        result = self.act('prepare',draft_ahead=True)
        self.job['ticket'] = result['ticket']
        self.assertTrue(self.act('draft')['ready'])
        self.assertFalse(self.chat.history)
        self.assertNotIn(HELPER,str(self.events))

    def test_corrected(self):
        self.draft()
        self.assertEqual(len(self.calls),3)
        self.assertNotIn('net',self.calls[1])
        self.assertNotIn('price.py',self.calls[1])
        self.assertIn(HELPER,self.calls[2])
        self.act('redirect')
        self.assertFalse(self.act('confirm',detail='Use gross.')['draft_reused'])
        self.assertIn(HELPER,self.calls[-1])
        self.assertNotIn('Use net.',self.calls[-1])
        self.assertNotIn('branch net',self.calls[-1])
        self.assertEqual(self.chat.history[0]['content'],TASK+'\n\nUser clarification:\nUse gross.')
        self.assertNotIn('scratch',str(self.chat.transcript))

    def test_shared_without_proposal(self):
        self.plan = PLAN.split(' | Assume:')[0]
        self.draft()
        self.assertEqual(len(self.calls),2)
        with self.assertRaises(ValueError):
            self.act('confirm',detail='')
        self.act('redirect')
        self.act('confirm',detail='Use gross.')
        self.assertIn(HELPER,self.calls[-1])
        job = dict(model='qwen4',messages=[dict(role='user',content=TASK)])
        q = ''.join(t for t,_ in self.engine.handle(job))
        self.assertNotIn('Confirm proposal',q)
        self.assertTrue(self.engine.pending.done.wait(2))
        self.assertFalse(self.engine.pending.result)
        self.assertEqual(self.engine.pending.code,HELPER)

    def test_confirm(self):
        self.draft()
        self.assertTrue(self.act('confirm',detail='Use net.')['draft_reused'])
        self.assertEqual(len(self.calls),3)

    def test_discard_or_changed_scope(self):
        for op,detail in [('discard','Use gross.'),('redirect','Change area to round up.'), ('redirect','Use a circle.'),
                          ('redirect','Use gross. Replace core/area.py.')]:
            self.chat = server.Chat(None)
            self.draft()
            self.act(op)
            self.act('confirm',detail=detail)
            self.assertNotIn(HELPER,self.calls[-1])

    def test_unsupported_or_failed_component(self):
        self.helper = '<write_to_file>bad</write_to_file>'
        self.draft()
        self.assertNotIn('bad',self.calls[-1])
        self.plan = PLAN.replace('core/area.py','unknown.py')
        self.calls.clear()
        self.draft()
        self.assertEqual(len(self.calls),2)

    def test_editor(self):
        for model in editor.MODELS:
            body = dict(model=model,messages=[dict(role='user',content='<task>'+TASK+'</task>\n'
                                        '<environment_details>extra.py\nsecrets.py</environment_details>')])
            def send(job):
                return ''.join(p for p,_ in self.engine.handle(job))
            q = send(body)
            self.assertIn('extra.py',self.calls[0])
            self.assertNotIn('secrets.py',self.calls[0])
            self.assertTrue(self.engine.pending.done.wait(2))
            self.assertNotIn(HELPER,q)
            self.assertIn(HELPER,self.calls[-1])
            follow = dict(body,messages=body['messages']+[dict(role='assistant',content=q),
                          dict(role='user',content='<answer>Rule: Use gross.</answer>')])
            with self.assertRaises(editor.Conflict):
                send(dict(follow,model='qwen4-off' if model=='qwen4' else 'qwen4'))
            self.assertEqual(send(follow),'corrected')
            self.assertIn(HELPER,self.calls[-1])
            self.assertNotIn('Use net.',self.calls[-1])
            self.calls.clear()

    def test_no_component_on_clear_request(self):
        self.plan = PLAN.split('Ask:')[0]+'Ask: NONE'
        job = dict(model='qwen4',messages=[dict(role='user',content=TASK)])
        list(self.engine.handle(job))
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.calls[1],TASK)

    def test_cancel_mid_component(self):
        started = threading.Event()
        resume = threading.Event()
        def slow(*args):
            started.set()
            resume.wait(2)
            return HELPER
        with patch.object(shared,'prepare',side_effect=slow):
            self.job['ticket']=self.act('prepare',draft_ahead=True)['ticket']
            thread=threading.Thread(target=self.act,args=('draft',))
            thread.start()
            self.assertTrue(started.wait(2))
            self.act('redirect')
            resume.set()
            thread.join(2)
            self.assertFalse(thread.is_alive())
            self.act('confirm',detail='Use gross.')
            self.assertNotIn(HELPER,self.calls[-1])


class Scope(unittest.TestCase):
    def test_boundaries(self):
        for bad in ['../area.py','/etc/a.py','secret.py','a.py/../foo.py']:
            self.assertFalse(shared.paths(bad))
        for task,existing,decision in [(TASK,['core/area.py'],''),(TASK,[],'Use area instead.'),
                                       ('--- files\n'+TASK,[],''),(TASK.replace('Create','Read'),[], '')]:
            self.assertIsNone(shared.candidate(task,'core/area.py',existing,decision))
        work = shared.candidate(TASK,'core/area.py',[],'Use net.')
        self.assertEqual(shared.validated(work,HELPER),HELPER)
        for bad in ['import site\n'+HELPER,HELPER.replace('w, h','w, k'),HELPER+'\nopen("x")',
                    HELPER.replace('w * h','price'),HELPER.replace('w * h','f()'),HELPER+'\n# <read_file>']:
            self.assertFalse(shared.validated(work,bad))
        for args in [dict(thought=False,stop='length'),dict(thought=True)]:
            self.assertFalse(shared.prepare(work,lambda *a:stream(HELPER,**args),threading.Event()))

    def test_flattened_cli_and_context_budget(self):
        task = TASK.replace('\n',' ')
        work = shared.candidate(task,'core/area.py',[],'Use gross.')
        self.assertNotIn('price.py',work.requirement)
        pending = editor.Pending(b'x','question','Use net.',True,work=work,code=HELPER)
        request = editor.payload(dict(model='qwen4',messages=[dict(role='system',content='s'*48000),
                                 dict(role='user',content=task)]))
        for n in (12000,32000):
            import io
            import json
            def tokenize(path,body):
                self.assertEqual(path,'tokenize')
                return io.BytesIO(json.dumps(dict(tokens=[1]*n)).encode())
            result = editor.Editor(tokenize).answer(pending, request, 'Use gross.')
            self.assertEqual(HELPER in result['messages'][-1]['content'],n==12000)

    def test_traced_imports(self):
        self.assertEqual(shared.dependencies('Use pkg/run.py', [dict(path='pkg/run.py',text='from .settings import X'),
                         dict(path='pkg/settings.py',text='X=4')]), ('pkg/run.py','pkg/settings.py'))
        self.assertEqual(shared.dependencies(SNAPSHOT),('pkg/run.py','pkg/settings.py'))
        self.assertFalse(shared.dependencies(SNAPSHOT+'\n--- pkg/run.py\nX=2'))
        self.assertFalse(shared.dependencies(SNAPSHOT.replace('Trace','Trace pkg/other.py and')))
