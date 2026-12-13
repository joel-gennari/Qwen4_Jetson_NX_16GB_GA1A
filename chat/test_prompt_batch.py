"""Verify adaptive batching independently of draft depth and reasoning."""
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import resident
import server
from test_server import mock_model


def metrics(n=385, cached=0, limit=128):
    return dict(qwen4_prompt_batch=limit, qwen4_prompt_peak=min(n,limit),
                qwen4_prompt_chunks=(n+limit-1)//limit, prompt_n=n, cache_n=cached)


def response(stats):
    choice = dict(delta=dict(content='83'), finish_reason='stop')
    return io.BytesIO(b'data: '+json.dumps(dict(choices=[choice],timings=stats)).encode()+b'\n\ndata: [DONE]\n')


class Adaptive(unittest.TestCase):
    def setUp(self):
        self.proc=Mock()
        self.proc.poll.return_value=None
        self.session=resident.Session(self.proc,b'resident29\n')
        self.chat=server.Chat(None, session=self.session)
        self.job=dict(op='send',question='Fix the bug.',mode='off',adaptive=True)
        self.events=[]

    def test_sizes(self):
        for n, limit in ((1,1024),(128,1024),(129,128),(512,128),(513,1024),(20000,1024)):
            self.assertEqual(server.prompt_batch(metrics(n,0,limit))['limit'],limit)
        self.assertEqual(server.prompt_batch(metrics(6,999,1024))['peak'],6)
        for stats in ({},metrics(128),metrics(130,1),metrics(255,0,1024),
                      dict(metrics(),qwen4_prompt_peak=129),dict(metrics(),qwen4_prompt_chunks=1),
                      dict(metrics(),qwen4_prompt_chunks=True)):
            with self.assertRaisesRegex(RuntimeError,'prompt batch'):
                server.prompt_batch(stats)

    def test_no_silent_fallback(self):
        for session in (None,resident.Session(self.proc,b'resident24\n')):
            chat=server.Chat(None,session=session)
            self.assertFalse(chat.state()['batch_available'])
            with self.assertRaisesRegex(ValueError,'resident'):
                chat.action(self.job,self.events.append)
        for bad in (1,128,'auto',{},None):
            with self.assertRaises(ValueError):
                self.chat.action(dict(self.job,adaptive=bad),self.events.append)

    @patch.object(server,'capacity',return_value=32768)
    @patch.object(server,'post')
    def test_scope(self,post,capacity):
        self.assertTrue(self.chat.state()['batch_available'])
        job=dict(self.job,think='short',lab='direct',verify=True)
        self.chat.action(dict(job,op='preview'),self.events.append)
        preview=self.events[-1]['context']
        self.assertTrue(preview['adaptive'])
        with self.assertRaisesRegex(ValueError,'Preview'):
            self.chat.action(dict(job,adaptive=False,preview=preview['digest']),self.events.append)
        post.assert_not_called()
        post.side_effect=[mock_model('tokenize',{}),response(metrics()),mock_model('tokenize',{}),
                          mock_model('',{}),mock_model('tokenize',{}),mock_model('',{})]
        self.chat.action(dict(job,preview=preview['digest']),self.events.append)
        self.assertEqual(self.events[-1]['prompt_batch'],dict(limit=128,peak=128,chunks=4))
        self.assertEqual(self.events[-1]['review']['status'],'same')
        self.chat.action(dict(self.job,adaptive=False),self.events.append)
        body,review,normal=[call.args[1] for call in post.call_args_list if call.args[0]!='tokenize']
        self.assertEqual(body['qwen4_prompt_batch'],'auto')
        self.assertEqual(body['qwen4_depth'],0)
        self.assertEqual(body['reasoning_budget_tokens'],512)
        self.assertFalse(body['cache_prompt'])
        for item in (review,normal):
            self.assertNotIn('qwen4_prompt_batch',item)
        self.assertTrue(normal['cache_prompt'])
        self.assertIsNone(self.events[-1]['prompt_batch'])

    @patch.object(server,'post',side_effect=mock_model)
    def test_wrong_router(self,post):
        props=dict(default_generation_settings=dict(n_ctx=32768),qwen4_depth_max=4)
        with patch.object(server.local,'open',return_value=io.BytesIO(json.dumps(props).encode())):
            with self.assertRaisesRegex(RuntimeError,'Adaptive'):
                self.chat.action(self.job,self.events.append)
        self.assertEqual(post.call_count,1)
        self.assertEqual(self.chat.history,[])

    @patch.object(server,'capacity',return_value=32768)
    @patch.object(server,'post',side_effect=mock_model)
    def test_missing_dispatch(self,post,capacity):
        with self.assertRaisesRegex(RuntimeError,'prompt batch'):
            self.chat.action(self.job,self.events.append)
        capacity.assert_called_once_with(check_resident=True,check_batch=True)
        self.assertTrue(post.call_args.args[1]['cache_prompt'])
        self.assertNotIn('qwen4_depth',post.call_args.args[1])
        self.assertEqual(self.chat.history,[])

    @patch.dict(os.environ,QWEN4_RESIDENT_VERSION='auto')
    def test_version(self):
        with patch.object(resident.sys,'platform','darwin'):
            self.assertIn('resident29/manifest',resident.command()[-1])
            os.environ['QWEN4_RESIDENT_VERSION']='24'
            self.assertEqual(resident.command()[-1],'exec bash ~/qwen4/resident24/session')
            os.environ['QWEN4_RESIDENT_VERSION']='bad'
            with self.assertRaises(ValueError):
                resident.command()
        os.environ['QWEN4_RESIDENT_VERSION']='auto'
        with TemporaryDirectory() as root,patch.object(resident.sys,'platform','linux'),patch.object(Path,'home',return_value=Path(root)):
            self.assertTrue(resident.command()[-1].endswith('resident24/session'))
            new=Path(root)/'qwen4/resident29'
            new.mkdir(parents=True)
            (new/'manifest').touch()
            self.assertEqual(resident.command(),['bash',str(new/'session')])
