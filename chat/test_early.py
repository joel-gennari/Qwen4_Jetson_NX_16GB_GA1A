"""No provisional answer may become an authoritative turn without a user decision."""
import threading
import unittest
from unittest.mock import patch

import server
from test_clarification import mock_model, stream


class DraftTests(unittest.TestCase):
    def setUp(self):
        self.chat = server.Chat(None)
        self.job = dict(mode='off', question='Fee?', fixed='  001 ', check_task=True, think='short')
        self.events = []
        self.requests = []
        self.plan = 'Task: charge\nPlan: compare\nAsk: Which fee? | Assume: Use net.'
        self.stop = 'stop'

        def post(path, payload):
            if path == 'tokenize':
                return mock_model(path, payload)
            self.requests.append(payload)
            if payload.get('reasoning_budget_tokens') == 256:
                return stream(self.plan)
            return stream('net draft' if len(self.requests) == 2 else 'new answer', stop=self.stop)

        for stub in (patch.object(server, 'post', side_effect=post),
                     patch.object(server, 'capacity', return_value=32768)):
            stub.start()
            self.addCleanup(stub.stop)

    def act(self, op, **kwargs):
        self.chat.action(dict(self.job, op=op, **kwargs), self.events.append)
        return self.events[-1]

    def prepare(self):
        row = self.act('prepare', draft_ahead=True)
        self.assertEqual(row['understanding']['assumption'], 'Use net.')
        self.assertIn('propose the single most likely rule', self.requests[-1]['messages'][-1]['content'])
        self.job['ticket'] = row['ticket']

    def test_only_accepted_rule_can_consume_draft(self):
        self.prepare()
        state = self.chat.state()
        self.assertEqual(self.act('draft'), {'ready': True})
        self.assertEqual(self.chat.state(), state)
        self.assertFalse(self.chat.history or self.chat.source or self.chat.pending_review)
        self.assertNotIn('net draft', str(self.events))
        for op in ('draft', 'confirm'):
            with self.assertRaises(ValueError):
                self.act(op)
        self.assertTrue(self.act('confirm', detail='Use net.')['draft_reused'])
        self.assertEqual(len(self.requests), 2)
        self.assertEqual(self.chat.history[-1]['content'], 'net draft')
        self.assertTrue(self.chat.history[0]['content'].endswith('  001 \n\nUser clarification:\nUse net.'))
        self.assertIsNone(self.chat.draft)
        with self.assertRaises(ValueError):
            self.act('confirm', detail='Use net.')

    def test_changed_decision_starts_over(self):
        self.prepare()
        self.act('draft')
        self.assertFalse(self.act('confirm', detail='Use gross.')['draft_reused'])
        self.assertNotIn('net', str(self.requests[-1]['messages']))
        self.assertNotIn('net', str(self.chat.history))
        self.assertEqual(self.chat.history[-1]['content'], 'new answer')
        self.assertTrue(self.requests[-1]['cache_prompt'])

    def test_cancel_during_generation(self):
        self.prepare()
        started, resume = threading.Event(), threading.Event()
        original = self.chat.generate

        def paused(*args):
            started.set()
            self.assertTrue(resume.wait(3))
            return original(*args)

        with patch.object(self.chat, 'generate', side_effect=paused):
            worker = threading.Thread(target=self.act, args=('draft',))
            worker.start()
            self.assertTrue(started.wait(3))
            self.act('discard')
            resume.set()
            worker.join(3)
        self.assertEqual(self.events[-1], {'ready': False})
        self.assertFalse(self.chat.history or self.chat.draft.result)
        self.assertFalse(self.act('confirm', detail='Use gross.')['draft_reused'])

    def test_no_review_or_history_until_confirmed(self):
        self.job['verify'] = 'short'
        with patch.object(server.answer_check, 'review', return_value={'status':'same'}) as review:
            self.prepare()
            self.act('draft')
            review.assert_not_called()
            self.act('confirm', detail='Use net.')
            review.assert_called_once()

    def test_invalidated_or_cut_off(self):
        self.prepare()
        self.stop = 'length'
        self.assertFalse(self.act('draft')['ready'])
        with self.assertRaises(ValueError):
            self.act('confirm', fixed='002', detail='Use net.')
        self.stop = 'stop'
        self.assertFalse(self.act('confirm', detail='Use net.')['draft_reused'])
        self.prepare()
        self.act('draft')
        self.act('reset')
        self.assertIsNone(self.chat.draft)
        with self.assertRaises(ValueError):
            self.act('confirm', detail='Use net.')

    def test_missing_rule_never_approves(self):
        self.plan = 'Task: fee\nPlan: compare\nAsk: Which fee?'
        row = self.act('prepare', draft_ahead=True)
        self.assertNotIn('assumption', row['understanding'])
        for op in ('draft', 'confirm'):
            with self.assertRaises(ValueError):
                self.act(op, ticket=row['ticket'])
        self.assertEqual(len(self.requests), 1)
