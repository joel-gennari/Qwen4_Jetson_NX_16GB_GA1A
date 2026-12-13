"""Opt-in lab requests stay bound to a fixed backend and one reviewed context."""
import os
import unittest
from unittest.mock import patch
import server
import lab
from test_server import mock_model


class Lab(unittest.TestCase):
    def setUp(self):
        with patch.dict(os.environ,QWEN4_EXPERIMENTAL_LAB=''):
            self.chat=server.Chat(None)
        self.events=[]
        self.body=dict(question='Fix the function',mode='off',think='short')

    def action(self,op,**extra):
        body=dict(self.body,op=op,**extra)
        self.chat.action(body,self.events.append)
        return self.events[-1]

    def test_disabled(self):
        self.assertFalse(self.chat.state()['lab_available'])
        with patch.object(server,'post') as post:
            for mode in lab.MODES:
                for op in ('preview','send'):
                    with self.assertRaises(ValueError):
                        self.action(op,lab=mode)
            post.assert_not_called()

    def test_invalid(self):
        self.chat.lab_available=True
        for bad in ('on','check','127.0.0.1',{},None,False):
            with self.assertRaises(ValueError):
                self.action('preview',lab=bad)
        with self.assertRaises(ValueError):
            lab.command('k16; bad')

    @patch.object(server,'post',side_effect=mock_model)
    @patch.object(lab,'completion',side_effect=mock_model)
    def test_send(self,completion,post):
        self.chat.lab_available=True
        for mode in lab.MODES:
            ctx=self.action('preview',lab=mode)['context']
            self.assertEqual(ctx['lab'],mode)
            self.assertEqual(ctx['budget'],512)
            with self.assertRaisesRegex(ValueError,'Preview again'):
                self.action('send',lab='off',preview=ctx['digest'])
            self.assertEqual(self.action('send',lab=mode,preview=ctx['digest'])['lab'],mode)
            selected,body=completion.call_args.args
            self.assertEqual(selected,mode)
            self.assertEqual(body['reasoning_budget_tokens'],512)
            self.assertEqual(body['max_tokens'],3072)
            self.assertEqual(post.call_args.args[0],'tokenize')
        self.assertEqual(completion.call_count,len(lab.MODES))
        self.assertEqual(len(self.chat.history),2*len(lab.MODES))

    @patch.object(server,'post',side_effect=mock_model)
    def test_failure_does_not_retry_or_append(self,post):
        self.chat.lab_available=True
        with patch.object(lab,'completion',side_effect=RuntimeError('busy')) as run:
            with self.assertRaisesRegex(RuntimeError,'busy'):
                self.action('send',lab='loop')
            run.assert_called_once()
        self.assertEqual(self.chat.history,[])
        self.assertEqual(post.call_count,1)

    @patch.object(lab,'completion')
    def test_capacity(self,completion):
        import io
        self.chat.lab_available=True
        with patch.object(server,'post',return_value=io.BytesIO(b'{"tokens":['+b'1,'*1200+b'1]}')):
            with self.assertRaisesRegex(ValueError,'shorter prompt'):
                self.action('send',lab='k16_alpha')
        completion.assert_not_called()

    def test_private_transport(self):
        import sys
        program="""import json,sys
payload=json.load(sys.stdin)
assert payload['cache_prompt'] is False
assert payload['question']=='λ'
print('ok')
"""
        with patch.object(lab,'command',return_value=[sys.executable,'-B','-c',program]):
            with lab.completion('loop',dict(question='λ')) as stream:
                self.assertEqual(stream.read(),b'ok\n')
        with patch.object(lab,'command',return_value=[sys.executable,'-B','-c','import sys;sys.stdin.read();sys.exit(1)']):
            with self.assertRaisesRegex(RuntimeError,'Experimental request failed'):
                with lab.completion('k16',{}) as stream:
                    self.assertEqual(stream.read(),b'')
        with patch.object(lab,'command') as command:
            with self.assertRaisesRegex(ValueError,'too large'):
                with lab.completion('k16',dict(question='x'*131072)):
                    pass
            command.assert_not_called()

    @patch.object(lab.subprocess,'run')
    def test_availability_requires_verified_install(self,run):
        with patch.dict(os.environ,QWEN4_EXPERIMENTAL_LAB='0'):
            self.assertFalse(lab.available())
            run.assert_not_called()
        with patch.dict(os.environ,QWEN4_EXPERIMENTAL_LAB='1'):
            run.return_value.returncode=0
            run.return_value.stdout=b'lab23\n'
            self.assertTrue(lab.available())
            run.return_value.returncode=1
            self.assertFalse(lab.available())
            run.side_effect=FileNotFoundError
            self.assertFalse(lab.available())

    @patch.object(server,'post',side_effect=mock_model)
    def test_restore_error_after_stream_does_not_save(self,post):
        from contextlib import contextmanager
        @contextmanager
        def failed(mode,payload):
            with mock_model(mode,payload) as stream:
                yield stream
            raise RuntimeError('Restoration failed')
        self.chat.lab_available=True
        with patch.object(lab,'completion',side_effect=failed):
            with self.assertRaisesRegex(RuntimeError,'Restoration failed'):
                self.action('send',lab='k16_alpha')
        self.assertTrue(self.events[-1]['restoring'])
        self.assertFalse(any('done' in event for event in self.events))
        self.assertEqual(self.chat.history,[])
        self.assertEqual(self.chat.transcript,[])
        post.assert_called_once()
