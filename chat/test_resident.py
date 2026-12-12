"""Model switching on one server must not silently fall back to the 4K helper."""
import io
import json
import unittest
from unittest.mock import Mock,patch

import server
from test_server import mock_model


class Resident(unittest.TestCase):
    def setUp(self):
        self.process=Mock()
        self.process.poll.return_value=None
        self.chat=server.Chat(None,session=self.process)
        self.events=[]
        self.job=dict(op='send',question='Calculate 37+46',mode='off',think='short')

    @patch.object(server,'post',side_effect=mock_model)
    @patch.object(server,'capacity',return_value=32768)
    @patch.object(server.experiments,'completion')
    def test_one_turn(self,isolated,capacity,post):
        self.assertTrue(self.chat.state()['resident'])
        self.assertFalse(self.chat.state()['lab_available'])
        self.chat.action(dict(self.job,lab='direct'),self.events.append)
        self.assertEqual(self.events[-1]['lab'],'direct')
        self.assertFalse(any('restoring' in e for e in self.events))
        observed=post.call_args.args[1]
        self.assertEqual(observed['reasoning_budget_tokens'],512)
        self.assertFalse(observed['cache_prompt'])
        self.assertEqual(observed['qwen4_depth'],0)
        self.chat.action(self.job,self.events.append)
        self.assertNotIn('qwen4_depth',post.call_args.args[1])
        self.assertTrue(post.call_args.args[1]['cache_prompt'])
        capacity.assert_called_with(check_resident=True)
        isolated.assert_not_called()

    def test_unsupported(self):
        for mode in ('k16','loop','k16_alpha',0):
            with self.assertRaises(ValueError):
                self.chat.action(dict(self.job,lab=mode),self.events.append)
        self.process.poll.return_value=1
        with self.assertRaisesRegex(RuntimeError,'ended'):
            self.chat.action(self.job,self.events.append)

    @patch.object(server,'post',side_effect=mock_model)
    def test_missing_capability(self,post):
        data=dict(default_generation_settings=dict(n_ctx=32768))
        with patch.object(server.local,'open',return_value=io.BytesIO(json.dumps(data).encode())):
            with self.assertRaisesRegex(RuntimeError,'unavailable'):
                self.chat.action(dict(self.job,lab='direct'),self.events.append)
        self.assertEqual(post.call_count,1)
        self.assertEqual(self.chat.history,[])

    @patch.object(server,'capacity',return_value=32768)
    def test_reject_unexpected_drafts(self,_):
        response=mock_model('',{}).read().replace(b'"timings":{',b'"timings":{"draft_n":3,')
        with patch.object(server,'post',side_effect=[mock_model('tokenize',{}),io.BytesIO(response)]):
            with self.assertRaisesRegex(RuntimeError,'speculation'):
                self.chat.action(dict(self.job,lab='direct'),self.events.append)
        self.assertEqual(self.chat.history,[])
