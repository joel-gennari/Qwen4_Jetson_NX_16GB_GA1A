"""Independent review must remain opt-in, scoped to one turn and separate from history."""
from http.client import IncompleteRead
import io
import json
import unittest
from unittest.mock import patch

import answer_check
import server
from test_server import mock_model


def reply(text, stop='stop'):
    delta = dict(content=text, reasoning_content='private-reasoning')
    event = dict(choices=[dict(delta=delta, finish_reason=stop)])
    return io.BytesIO(b'data: '+json.dumps(event).encode()+b'\n\ndata: [DONE]\n')


class SecondOpinion(unittest.TestCase):
    def setUp(self):
        self.chat = server.Chat(None)
        self.job = dict(op='send', mode='off', question='What does 90 - 7 return?', verify=True)
        self.events = []
        self.calls = []
        self.candidate = '83'
        self.followup = reply('84')
        self.limit = patch.object(server, 'capacity', return_value=32768).start()
        patch.object(server, 'post', side_effect=self.post).start()
        self.addCleanup(patch.stopall)

    def post(self, path, payload):
        if path == 'tokenize':
            return mock_model(path, payload)
        self.calls.append(payload)
        if len(self.calls) == 2:
            if isinstance(self.followup, Exception):
                raise self.followup
            return self.followup
        return reply(self.candidate)

    def send(self, **args):
        self.chat.action(dict(self.job, **args), self.events.append)
        return self.events[-1]

    def test_fresh_request(self):
        self.chat.history = [dict(role='user', content='old files'),dict(role='assistant',content='old answer')]
        first = self.send(think='short')
        self.assertEqual(first['review']['suggestion'], '84')
        self.assertEqual(len(self.calls), 2)
        one, two = self.calls
        self.assertEqual(one['reasoning_budget_tokens'],512)
        self.assertNotIn('reasoning_budget_tokens',two)
        self.assertFalse(two['cache_prompt'])
        self.assertFalse(two['chat_template_kwargs']['enable_thinking'])
        self.assertEqual(two['messages'],[dict(role='user',content=answer_check.prompt(self.job['question'],'83'))])
        self.assertNotIn('old files',str(two))
        self.assertEqual(self.chat.history[-1]['content'],'83')
        self.assertNotIn('private-reasoning',str(self.chat.state())+str(self.events)+str(self.calls))
        self.assertEqual(self.chat.state()['reviews'][0],first['review'])
        self.send(verify=False)
        self.assertEqual(len(self.calls),3)
        self.assertFalse(any('84' in m['content'] for m in self.calls[-1]['messages']))
        self.send(op='reset')
        self.assertEqual(self.chat.state()['reviews'],{})

    def test_preview_and_validation(self):
        original = self.send(op='preview',verify=False)['context']
        checked = self.send(op='preview')['context']
        self.assertTrue(checked['verify'])
        self.assertNotEqual(original['digest'],checked['digest'])
        with self.assertRaises(ValueError):
            self.send(preview=original['digest'])
        with self.assertRaises(ValueError):
            self.send(verify='no')
        self.assertEqual(self.calls,[])

    def test_independent_budget(self):
        result=self.send(verify='short')
        self.assertTrue(result['review']['short'])
        self.assertNotIn('reasoning_budget_tokens',self.calls[0])
        self.assertEqual(self.calls[1]['reasoning_budget_tokens'],512)
        self.assertTrue(self.calls[1]['chat_template_kwargs']['enable_thinking'])
        self.assertNotIn('private-reasoning',str(self.chat.state())+str(self.events))

    def test_unconfirmed(self):
        self.followup=mock_model('',{})
        self.assertEqual(self.send(verify='short')['review']['status'],'unconfirmed')

    def test_agreement(self):
        self.followup = reply('83\n')
        result = self.send()
        self.assertTrue(any(row.get('checking') for row in self.events))
        self.assertEqual(result['review']['status'],'same')
        self.assertNotIn('suggestion',result['review'])

    def test_cutoff(self):
        self.followup = reply('incomplete', 'length')
        review = self.send()['review']
        self.assertEqual(review['status'],'cutoff')
        self.assertNotIn('incomplete',str(self.chat.state()))

    def test_transport_failure(self):
        self.followup = IncompleteRead(b'not-for-display')
        result = self.send()
        self.assertEqual(result['review']['status'],'unavailable')
        self.assertEqual(self.chat.history[-1]['content'],'83')
        self.assertNotIn('not-for-display',str(result))

    def test_room_and_primary_cutoff(self):
        self.limit.side_effect = [32768,2100]
        self.assertEqual(self.send()['review']['status'],'too_long')
        self.assertEqual(len(self.calls),1)
        self.assertEqual(answer_check.review('q','unfinished','error',None,None)['status'],'incomplete')

    def test_review_partial(self):
        with patch.object(server, 'post', side_effect=[mock_model('tokenize',{}),reply('return','length'),
                                                       mock_model('tokenize',{}),reply('return 83')]):
            result=self.send()
        self.assertEqual(result['done'],'length')
        self.assertTrue(result['review']['partial'])
        self.assertEqual(result['review']['suggestion'],'return 83')
        self.assertEqual(self.chat.history[-1]['content'],'return')

    def test_later_review(self):
        first=self.send(verify=False)
        self.assertEqual(len(self.calls),1)
        self.assertTrue(first['review_id'])
        self.assertEqual(self.chat.state()['review_id'],first['review_id'])
        job=dict(op='review',review_id=first['review_id'])
        for bad in (dict(job,review_id='old'),dict(job,draft='unrelated')):
            with self.assertRaises(ValueError):
                self.chat.action(bad,self.events.append)
        self.chat.action(job,self.events.append)
        self.assertEqual(self.events[-1]['reviewed']['suggestion'],'84')
        self.assertEqual(self.calls[1]['reasoning_budget_tokens'],512)
        self.assertEqual(self.calls[1]['messages'],[dict(role='user',content=answer_check.prompt(self.job['question'],'83'))])
        self.assertEqual(self.chat.history[-1]['content'],'83')
        self.assertIsNone(self.chat.state()['review_id'])
        with self.assertRaises(ValueError):
            self.chat.action(job,self.events.append)
        self.assertEqual(len(self.calls),2)

    def test_superseded_review(self):
        key=self.send(verify=False)['review_id']
        self.send(verify=False)
        job=dict(op='review',review_id=key)
        with self.assertRaises(ValueError):
            self.chat.action(job,self.events.append)
        self.send(op='reset')
        self.assertIsNone(self.chat.state()['review_id'])

    def test_direct_does_not_carry_over(self):
        from unittest.mock import Mock
        self.chat.session = Mock()
        self.chat.session.poll.return_value = None
        self.send(lab='direct')
        self.assertEqual(self.calls[0]['qwen4_depth'],0)
        self.assertNotIn('qwen4_depth',self.calls[1])
