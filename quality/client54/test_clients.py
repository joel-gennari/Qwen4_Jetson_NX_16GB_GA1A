"""Protocol, task and admission boundaries. No device or model."""
from copy import deepcopy
import unittest
from unittest.mock import Mock

from quality.client54 import compare, tasks


class Boundary(unittest.TestCase):
    def test_data_is_private(self):
        for case in [tasks.PROBE,*tasks.TASKS]:
            self.assertNotIn(case.fixture,case.question)
            self.assertNotIn(case.fixture,case.followup)

    def test_forbidden_read(self):
        for value in ['../fixture.txt','/tmp/fixture.txt','fixture.txt; other','project/fixture.txt']:
            with self.assertRaises(ValueError):
                compare.read_args([dict(tool='Read',args=dict(file_path=value))])
        read = dict(tool='Read',args=dict(file_path='fixture.txt'))
        self.assertEqual(compare.read_args([read]),read['args'])
        for items in [[read,read],[dict(tool='Write',args=read['args'])]]:
            with self.assertRaises(ValueError):
                compare.read_args(items)

    def test_xml(self):
        def deliver(content,phase=0,reason='stop'):
            return compare.validated(dict(status=200,thought=False,
                events=[dict(text=content),dict(stop=reason)]),False,phase)
        xml = '<read_file><path>fixture.txt</path><task_progress>Check</task_progress></read_file>'
        self.assertEqual(deliver(xml),xml)
        for value in [xml+xml,xml.replace('fixture','unrelated'),xml.replace('Check','<command>')]:
            with self.assertRaises(ValueError):
                deliver(value)
        for phase,reason in [(1,'stop'),(0,'length')]:
            with self.assertRaises(ValueError):
                deliver(xml,phase,reason)
        reply = '<attempt_completion><result>done</result></attempt_completion>'
        self.assertEqual(deliver(reply,2),reply)
        with self.assertRaises(ValueError):
            deliver(reply.replace('</attempt_completion>','<task_progress>done</task_progress>'),1)

    def test_token_ceiling(self):
        call = Mock(return_value=dict(status=200,data=dict(input_tokens=29696)))
        body = dict(stream=True)
        original = deepcopy(body)
        self.assertEqual(compare.count(call,'v1/messages',body),29696)
        self.assertEqual(body,original)
        call.return_value['data']['input_tokens']+=1
        with self.assertRaises(ValueError):
            compare.count(call,'v1/chat/completions',body)
        self.assertEqual(call.call_args.args[0],'v1/chat/completions/input_tokens')


class Delivery(unittest.TestCase):
    def test_only_remind_after_read(self):
        from quality.client54.delivery import remind
        body = dict(messages=[dict(role='system',content='Use <attempt_completion>'),
            dict(role='user',content='<task>Read a file</task>'),
            dict(role='assistant',content='<read_file><path>fixture.txt</path></read_file>'),
            dict(role='user',content=[dict(type='text',text="[read_file for 'fixture.txt'] Result: value")])])
        before = deepcopy(body)
        result = remind(body)
        self.assertEqual(body,before)
        self.assertEqual(result['messages'][-1]['content'][:-1],body['messages'][-1]['content'])
        body['messages'][2]['content']='Some text'
        self.assertIs(remind(body),body)

    def test_delivery_rejects_actions_and_partial_results(self):
        from quality.client54.delivery import grade
        def check(text,stop='stop',thought=True):
            return grade(dict(status=200,thought=thought,events=[dict(text=text),dict(stop=stop)]),'Done')
        valid = '<attempt_completion><result>Done</result></attempt_completion>'
        self.assertEqual(check(valid),'pass')
        self.assertEqual(check(valid+'<command>other</command>'),'action')
        self.assertEqual(check(valid[:-3]),'format')
        self.assertEqual(check(valid.replace('Done','Some')),'wrong')
        self.assertEqual(check(valid,'length'),'cutoff')
        self.assertEqual(check(valid,thought=False),'unconfirmed')

    def test_idle_resume_checks_slot(self):
        from unittest.mock import patch
        from quality.client54 import transport
        with patch.object(transport.time,'sleep') as wait, patch.object(transport,'ssh') as run:
            run.return_value='1800'
            with self.assertRaises(RuntimeError):
                transport.idle_break()
            wait.assert_called_once_with(630)
            run.side_effect=['2100','[{"is_processing":true,"n_ctx":32768}]']
            with self.assertRaises(RuntimeError):
                transport.idle_break()
            run.side_effect=['2100','[{"is_processing":false,"n_ctx":32768}]']
            transport.idle_break()
