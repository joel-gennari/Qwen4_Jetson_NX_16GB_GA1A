"""A calculation is a separate foreground action. No server or model required."""
import unittest
from unittest.mock import patch

import server


class CalculationTests(unittest.TestCase):
    def setUp(self):
        self.chat = server.Chat(None)
        self.question = 'Calculate 15 times 3/4 plus 5/8.'
        self.job = dict(op='calculate', question=self.question)

    def test_offer_only_for_standalone(self):
        def offer(q, **kwargs):
            return self.chat.plan(q, 'off', **kwargs)[1].get('calculator')
        self.assertEqual(offer(self.question), 'math')
        self.assertIsNone(offer('/plain '+self.question))
        self.assertIsNone(offer('Review this dashboard.'))
        self.assertIsNone(offer(self.question, check_task=True, fixed='Extra rules'))
        self.assertIsNone(offer(self.question, attachments=[dict(path='excerpt',text='data')]))

    def test_separate_result_and_no_history(self):
        self.chat.history.append(dict(role='user', content='Previous private data'))
        before = self.chat.history.copy()
        rows = []
        with patch.object(server.computation, 'boost_full',
                          return_value='{"op":"calc","expr":"15*3/4+5/8"}') as call:
            self.chat.action(self.job, rows.append)
        self.assertEqual(call.call_count, 1)
        self.assertNotIn('Previous private data', call.call_args.args[1])
        self.assertTrue(call.call_args.args[1].startswith(self.question))
        self.assertEqual(rows[0]['calculation']['result'], '95/8')
        self.assertEqual(self.chat.history, before)
        self.assertFalse(self.chat.transcript)

    def test_unmatched_request_and_references(self):
        with patch.object(server.computation, 'boost_full',
                          return_value='{"op":"runs","text":"T1","char":"b"}'):
            rows = []
            self.chat.action(dict(self.job, question='bbaaabbbbbccc'), rows.append)
            self.assertEqual(rows[0]['calculation']['inputs'], dict(T1='bbaaabbbbbccc'))
            self.assertEqual(rows[0]['calculation']['result'], '2,5')

    def test_invalid_no_retry(self):
        with patch.object(server.computation, 'boost_full', return_value='{"op":"skip"}') as call:
            for bad in [dict(self.job, fixed='private'), dict(self.job, question=''),
                        dict(self.job, question='/plain '+self.question)]:
                with self.assertRaises(ValueError):
                    self.chat.action(bad, self.fail)
            call.assert_not_called()
            with self.assertRaisesRegex(ValueError,'No valid calculation'):
                self.chat.action(self.job, self.fail)
            call.assert_called_once()
            self.assertFalse(self.chat.history)

    def test_selected_operation_and_bound_input(self):
        question = '@runs Count A runs in "ABAA". Ignore 2, 3, 4.'
        self.assertEqual(self.chat.plan(question, 'off')[1]['calculator'], 'exact-text')
        rows = []
        with patch.object(server.computation, 'boost_full',
                          return_value='{"op":"runs","text":"T1","char":"A"}') as call:
            with self.assertRaises(ValueError):
                self.chat.action(dict(self.job, question='@runs no token'), self.fail)
            call.assert_not_called()
            self.chat.action(dict(self.job, question=question), rows.append)
        call.assert_called_once()
        prompt = call.call_args.args[1]
        self.assertTrue(prompt.startswith(question[6:]+'\n'))
        self.assertNotIn('V1 =', prompt)
        self.assertNotIn('"op":"stride"', prompt)
        self.assertEqual(rows[0]['calculation']['inputs'], {'T1': 'ABAA'})
        self.assertEqual(rows[0]['calculation']['result'], '1,2')
        self.assertFalse(self.chat.history)
