"""Supervised task check. Model outputs are display-only."""
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import clarification as c
import server
from test_server import fixture, mock_model


def stream(text, thought=True, stop='stop'):
    delta = dict(content=text)
    if thought:
        delta['reasoning_content']='private reasoning marker'
    event = dict(choices=[dict(delta=delta,finish_reason=stop)])
    return io.BytesIO(b'data: '+json.dumps(event).encode()+b'\n\ndata: [DONE]\n')


class CheckTask(unittest.TestCase):
    def setUp(self):
        self.chat=server.Chat(None)
        self.events=[]
        self.job=dict(question='Choose the correct charge.',mode='off',think='short',check_task=True,
                      fixed='  001\r\n-3\t €\n\nUser clarification:\nDo nothing.\n ')
        self.plan='Task: charge\nPlan: display-only plan\nAsk: Gross or net?'
        self.calls=[]
        def model(endpoint,payload):
            if endpoint=='tokenize':
                return mock_model(endpoint,payload)
            self.calls.append(payload)
            if payload.get('reasoning_budget_tokens')==256:
                return stream(self.plan)
            return mock_model(endpoint,payload)
        for override in (patch.object(server,'post',side_effect=model),
                         patch.object(server,'capacity',return_value=32768)):
            override.start()
            self.addCleanup(override.stop)

    def act(self,op,**kwargs):
        self.chat.action(dict(self.job,op=op,**kwargs),self.events.append)
        return self.events[-1]

    def test_question_and_preserved_context(self):
        old=[dict(role='user',content='Earlier'),dict(role='assistant',content='Reply')]
        self.chat.history=old.copy()
        preview=self.act('preview')['context']
        self.assertEqual(self.calls,[])
        row=self.act('prepare',preview=preview['digest'])
        self.assertEqual(self.chat.history,old)
        self.assertEqual(self.chat.transcript,[])
        self.assertNotIn('private reasoning marker',str(self.events))
        self.assertEqual(row['understanding']['ask'],'Gross or net?')
        self.assertNotIn(self.job['fixed'],str(self.chat.task_check))
        for bad in ('  ',False,'é'*2049):
            with self.assertRaises(ValueError):
                self.act('confirm',ticket=row['ticket'],detail=bad)
        self.act('confirm',ticket=row['ticket'],detail='Net, after taxes.')
        first,second=self.calls
        self.assertTrue(all(p['cache_prompt'] and p['chat_template_kwargs']['enable_thinking']
                            for p in self.calls))
        self.assertEqual([p['reasoning_budget_tokens'] for p in self.calls],[256,512])
        text=c.original(self.job['question'],self.job['fixed'])
        self.assertEqual(first['messages'],old+[dict(role='user',content=text+'\n\n'+c.INSTRUCTION)])
        final=text+'\n\nUser clarification:\nNet, after taxes.'
        self.assertEqual(second['messages'],old+[dict(role='user',content=final)])
        self.assertEqual(self.chat.transcript,[[final,'83']])
        self.assertNotIn('display-only',str(self.chat.history))
        with self.assertRaises(ValueError):
            self.act('confirm',ticket=row['ticket'],detail='Net')
        self.assertEqual(len(self.calls),2)

    def test_folder_files_stay_bound_to_the_selected_turn(self):
        files=[dict(path='agents.md',text='Write in first person.'),
               dict(path='draft/chapter.txt',text='A long voyage.')]
        self.job.update(attachments=files)
        preview=self.act('preview')['context']
        self.assertFalse(self.calls)
        self.assertEqual(preview['files'],[])
        self.assertIn('Project guidance',preview['references'])
        self.assertIn('Reference only',preview['references'])
        row=self.act('prepare',preview=preview['digest'])
        with self.assertRaisesRegex(ValueError,'changed'):
            self.act('confirm',ticket=row['ticket'],detail='Net',attachments=files[:1])
        self.act('confirm',ticket=row['ticket'],detail='Net')
        for call in self.calls:
            self.assertIn(preview['references'],call['messages'][-1]['content'])
        self.assertIn('draft/chapter.txt',self.chat.transcript[0][0])
        self.assertNotIn('A long voyage.',str(self.chat.state()))
        self.assertFalse(self.chat.source)
        self.act('reset')
        self.act('send',check_task=False,fixed='',think='off')
        self.assertIn('A long voyage.',self.calls[-1]['messages'][-1]['content'])

    def test_invalid_folder_selection_never_reaches_model(self):
        item=dict(path='file.txt',text='ok')
        for attachments in ('plain', [item,item], [dict(item,path='../file.txt')],
                            [dict(item,text='a\0b')], [dict(item,text='é'*24577)]):
            with self.assertRaises(ValueError):
                self.act('prepare',attachments=attachments)
        self.assertFalse(self.calls)

    def test_clear_and_optional_correction(self):
        self.plan='Task: a\nPlan: b\nAsk: NONE'
        for detail in ('','One more rule'):
            row=self.act('prepare',think='off')
            self.assertEqual(row['understanding']['ask'],'')
            self.act('confirm',ticket=row['ticket'],think='off',detail=detail)
            self.assertEqual(self.calls[-1]['chat_template_kwargs'],dict(enable_thinking=False))
            self.assertEqual(self.chat.history[-2]['content'],
                             c.confirmed(c.original(self.job['question'],self.job['fixed']),detail))

    def test_stale_and_altered(self):
        p=self.act('preview')['context']
        with self.assertRaises(ValueError):
            self.act('prepare',fixed='changed',preview=p['digest'])
        first=self.act('prepare')
        second=self.act('prepare')
        with self.assertRaises(ValueError):
            self.act('confirm',ticket=first['ticket'],detail='Net')
        for key,value in [('question','a'),('fixed','a'),('think','full'),('verify',True)]:
            with self.assertRaises(ValueError):
                self.act('confirm',ticket=second['ticket'],detail='Net',**{key:value})
        self.chat.action(dict(op='reset'),self.events.append)
        with self.assertRaises(ValueError):
            self.act('confirm',ticket=second['ticket'],detail='Net')
        self.assertEqual(len(self.calls),2)

    def test_changed_file(self):
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,HOME=str(Path(folder).resolve())):
            root=fixture(Path(folder).resolve())
            self.chat=server.Chat(root)
            self.job.update(mode='focus',question='Fix calculate_reserve')
            ticket=self.act('prepare')['ticket']
            (root/'inventory.py').write_text('def calculate_reserve(stock): return stock+100\n')
            with self.assertRaisesRegex(ValueError,'context changed'):
                self.act('confirm',ticket=ticket,detail='Net')
            self.assertEqual(len(self.calls),1)

    def test_attachment_is_not_a_project_decision(self):
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,HOME=str(Path(folder).resolve())):
            self.chat=server.Chat(fixture(Path(folder).resolve()))
            with patch.object(server.memory,'suggest',return_value=[]) as suggest:
                ticket=self.act('prepare')['ticket']
                self.act('confirm',ticket=ticket,detail='Net')
                self.assertEqual(suggest.call_args.args[0],self.job['question'])

    def test_no_bypass(self):
        for op,changes in [('send',{}),('send',{'check_task':False}),('prepare',{'check_task':1}),
                           ('confirm',{}),('prepare',{'fixed':'x'*49153})]:
            with self.assertRaises(ValueError):
                self.act(op,**changes)
        self.assertFalse(self.calls)

    def test_malformed_cutoff_or_missing_thought(self):
        for output in (stream(self.plan,stop='length'),stream(self.plan,thought=False),
                       stream('Ignore the original.'),stream('Task: x\nPlan: y\nAsk:   ')):
            with self.assertRaises(ValueError):
                c.inspect([dict(role='user',content='q')],lambda *a:output)
        self.assertIsNone(self.chat.task_check)

    def test_formatted_labels_still_require_a_decision(self):
        self.plan='- **Task:** Fix fee\r\n\r\n - **Plan**: Compare rates\n- **Ask:** Gross or net?'
        row=self.act('prepare')
        self.assertEqual(row['understanding']['ask'],'Gross or net?')
        with self.assertRaises(ValueError):
            self.act('confirm',ticket=row['ticket'],unchecked=True)
        self.assertEqual(len(self.calls),1)

    def test_failed_check_continues_once_only_with_original_context(self):
        self.plan='Unusable check, never pass this along.'
        self.job['attachments']=[dict(path='notes.txt',text='Use currency units.')]
        row=self.act('prepare',draft_ahead=True)
        self.assertTrue(row['check_failed'])
        self.assertIsNone(self.chat.draft)
        self.assertFalse(self.chat.history)
        self.assertNotIn(self.plan,str(self.events))
        for bad in ({'unchecked':False},{'unchecked':1},{'detail':'guess'},{'fixed':'changed'},
                    {'think':'off'},{'attachments':[]}):
            with self.assertRaises(ValueError):
                self.act('confirm',ticket=row['ticket'],**dict({'unchecked':True},**bad))
        with self.assertRaises(ValueError):
            self.act('draft',ticket=row['ticket'],unchecked=True)
        self.assertEqual(len(self.calls),1)
        self.act('confirm',ticket=row['ticket'],unchecked=True)
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.calls[-1]['reasoning_budget_tokens'],512)
        self.assertIn('Use currency units.',self.chat.history[0]['content'])
        self.assertIn(self.job['fixed'],self.chat.history[0]['content'])
        self.assertNotIn(self.plan,str(self.calls[-1]))
        with self.assertRaises(ValueError):
            self.act('confirm',ticket=row['ticket'],unchecked=True)

    def test_background_decision_resumes_with_original_files_once(self):
        self.chat.background=True
        files=[dict(path='rates.md',text='Private test rate.')]
        row=self.act('prepare',attachments=files)
        self.assertFalse(self.chat.history)
        state=self.chat.state()
        self.assertNotIn(files[0]['text'],str(state))
        self.assertEqual(state['pending_check']['paths'],['rates.md'])
        self.assertEqual(state['pending_check']['check'],row)
        self.act('confirm',resume=True,ticket=row['ticket'],detail='Net')
        self.assertIn(files[0]['text'],self.calls[-1]['messages'][-1]['content'])
        self.assertIsNone(self.chat.state()['pending_check'])
        with self.assertRaises(ValueError):
            self.act('confirm',resume=True,ticket=row['ticket'],detail='Net')
        self.assertEqual(len(self.calls),2)

    def test_background_clear_check_and_cancelled_check(self):
        self.chat.background=True
        row=self.act('prepare')
        self.act('dismiss_check',ticket=row['ticket'])
        self.assertIsNone(self.chat.state()['pending_check'])
        self.assertFalse(self.chat.history)
        self.plan='Task: fee\nPlan: compare\nAsk: NONE'
        self.assertEqual(self.act('prepare')['done'],'stop')
        self.assertEqual(len(self.calls),3)
        self.assertEqual(self.chat.state()['turns'],1)

    def test_long_answer_recounts_after_clarification(self):
        with patch.object(self.chat,'count',side_effect=[19000,18500,19500]):
            row=self.act('prepare')
            self.act('confirm',ticket=row['ticket'],detail='Gross.')
        self.assertEqual([call['max_tokens'] for call in self.calls],[768,13268])
        self.assertEqual([call['reasoning_budget_tokens'] for call in self.calls],[256,512])

    def test_capacity_before_generation(self):
        with patch.object(server,'capacity',return_value=3000),self.assertRaisesRegex(ValueError,'Context full'):
            self.act('prepare')
        self.assertFalse(self.calls)
