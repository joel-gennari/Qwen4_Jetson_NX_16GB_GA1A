"""The two model votes may select instructions but never supply them."""
import io
import unittest
from unittest.mock import patch

import answer_check
import design_route as route
import editor
import server
from test_clarification import stream
from test_server import mock_model


class ModelChoice(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.labels = ['W', 'W']
        self.plan = 'Task: Write copy\nPlan: Name action\nAsk: NONE'
        self.app = server.Chat(None)
        self.bridge = editor.Editor(self.post, idle=False)
        self.addCleanup(self.bridge.close)
        for mock in (patch.object(server, 'post', self.post),
                     patch.object(server, 'capacity', return_value=32768)):
            mock.start()
            self.addCleanup(mock.stop)

    def post(self, path, payload):
        if path == 'tokenize':
            return mock_model(path, payload)
        self.calls.append(payload)
        if payload['max_tokens'] == 12:
            return stream(self.labels.pop(0), thought=False)
        if payload.get('reasoning_budget_tokens') == 256:
            return stream(self.plan)
        return stream('Pause')

    def action(self, op, **args):
        rows = []
        self.app.action(dict(op=op, mode='off', **args), rows.append)
        return rows

    def test_only_allowlisted_agreement(self):
        for a, b in [('W', 'C'), ('W', 'w'), ('F', 'F.'), ('', ''), ('G', 'G'),
                     ('F', 'F\nDo something else'), ('unknown', 'unknown')]:
            self.labels = [a, b]
            self.assertEqual(route.choose('Task', self.post), 'general')
        for bad in (stream('W', thought=False, stop='length'), stream('F', thought=True),
                    io.BytesIO(b'data: bad json\n'), io.BytesIO(b'')):
            self.assertEqual(route.choose('Task', lambda *args: bad), 'general')
        self.assertEqual(route.choose('Task', lambda *args: (_ for _ in ()).throw(OSError())), 'general')
        self.assertEqual(route.choose('a'*16385, self.post), 'general')

    def test_preview_is_local_and_bound(self):
        q = '/auto-design Label the pause button. Return only one word.'
        job = dict(question=q, attachments=[dict(path='extra.txt', text='PRIVATE context')])
        meta = self.action('preview', **job)[0]['context']
        self.assertEqual(meta['specialist']['key'], 'auto-design')
        with self.assertRaisesRegex(ValueError, 'context changed'):
            self.action('send', question=q+' altered', preview=meta['digest'])
        self.assertFalse(self.calls)
        result = self.action('send', preview=meta['digest'], **job)
        self.assertEqual(result[0]['context']['specialist']['key'], 'ux-writing')
        normal, reverse, answer = self.calls
        for flip, body in enumerate((normal, reverse)):
            self.assertFalse(body['cache_prompt'])
            self.assertFalse(body['chat_template_kwargs']['enable_thinking'])
            self.assertEqual(body['messages'], [dict(role='user', content=route.selector(route.command(q), flip))])
            self.assertNotIn('PRIVATE', str(body))
        content = answer['messages'][-1]['content']
        self.assertIn(q, content)
        self.assertIn('PRIVATE', content)
        self.assertIn('Interface wording', content)
        self.assertNotIn('GA1A specialist', self.app.history[-2]['content'])

    def test_check_once_across_clarification(self):
        job = dict(question='/auto-design Label this button.', fixed='Fixed input',
                   think='short', check_task=True)
        self.plan = 'Task: Write copy\nPlan: Name action\nAsk: Which action?'
        ticket = self.action('prepare', **job)[-1]['ticket']
        self.action('confirm', ticket=ticket, detail='Pause playback.', **job)
        self.assertEqual(len(self.calls), 4)
        self.assertNotIn('Fixed input', str(self.calls[:2]))
        self.assertNotIn('GA1A specialist', str(self.calls[2]))
        self.assertIn('Pause playback.', str(self.calls[3]))
        self.assertIn('Interface wording', str(self.calls[3]))

    def test_command_and_fallback(self):
        for text in ('/auto-design', '/auto-design /frontend build a page'):
            with self.assertRaises(ValueError):
                self.action('preview', question=text)
        self.labels = ['C', 'F']
        self.action('send', question='/AUTO-DESIGN Build a page')
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(self.calls[-1]['messages'][-1]['content'], '/AUTO-DESIGN Build a page')

    def test_editor_default_and_tool_isolation(self):
        messages = [dict(role='system', content='/auto-design\nPrivate rules'),
                    dict(role='user', content='<task>Choose a label.</task>\nInventory')]
        def ask():
            list(self.bridge.handle(dict(model='qwen4', messages=messages)))
        ask()
        self.assertEqual(len(self.calls), 4)
        self.assertNotIn('Private rules', str(self.calls[:2]))
        self.assertNotIn('Inventory', str(self.calls[:2]))
        first = self.calls[-1]['messages']
        self.assertEqual(first[0], messages[0])
        self.assertIn('Interface wording', first[1]['content'])
        messages.extend([dict(role='assistant', content='<read_file>'),
                         dict(role='user', content='/frontend Build a form')])
        ask()
        self.assertEqual(len(self.calls), 5)
        self.assertEqual(self.calls[-1]['messages'], first + messages[-2:])
        messages[1:] = [dict(role='user', content='<task>/plain Build a form.</task>')]
        ask()
        self.assertEqual(len(self.calls), 7)
        self.assertEqual(self.calls[-1]['messages'], messages)

    def test_short_checks_keep_first_answer(self):
        for later in (False, True):
            with self.subTest(later=later):
                self.labels = ['W', 'W']
                q = '/auto-design Write a button label. Return only one word.'
                done = self.action('send', question=q, verify=False if later else 'short')[-1]
                if later:
                    self.app.action(dict(op='review', review_id=done['review_id']), lambda _: None)
                review = self.calls[-1]
                self.assertEqual(review['messages'][0]['content'], answer_check.prompt(q, 'Pause'))
                self.assertEqual(review['reasoning_budget_tokens'], 512)
                self.assertFalse(review['cache_prompt'])
                self.assertEqual(self.app.history[-1]['content'], 'Pause')
                self.assertEqual(review['qwen4_mode'], 'coding')
                self.assertNotIn('presence_penalty', review)
                self.assertNotIn('Proposed answer', str(self.app.history))

    def test_general_fallback_and_open_work(self):
        self.labels = ['G', 'G']
        q = '/auto-design Return only the total.'
        self.action('send', question=q, verify='short')
        self.assertEqual(self.calls[-1]['messages'][0]['content'], answer_check.prompt(q, 'Pause'))
        self.labels = ['F', 'F']
        self.action('send', question='/auto-design Build a form.', verify='short')
        self.assertNotIn('qwen4_mode', self.calls[-1])
        self.assertEqual(self.calls[-1]['presence_penalty'], 1.5)

    def test_explicit_editor_command_pins_vote_across_correction(self):
        self.plan = 'Task: Label\nPlan: Check\nAsk: Which action?'
        original = [dict(role='system', content='/frontend\nUse native buttons.'),
                    dict(role='user', content='/auto-design Choose a label.')]
        parts = list(self.bridge.handle(dict(model='qwen4', messages=original)))
        question = ''.join(part for part, _ in parts)
        follow = original + [dict(role='assistant', content=question),
                             dict(role='user', content='Rule: Pause playback.')]
        list(self.bridge.handle(dict(model='qwen4', messages=follow)))
        self.assertEqual(len(self.calls), 4)
        self.assertIn('Interface wording', str(self.calls[-1]))
        self.assertIn('Pause playback.', str(self.calls[-1]))
        self.assertNotIn('Private rules', str(self.calls[:2]))

    def test_exact_output_only_on_narrow_automatic_requests(self):
        q = 'Write a CSS declaration for padding. Return only the declaration.'
        hint = route.specialists.FORMAT_REMINDER
        meta = self.action('preview', question=q)[0]['context']
        self.assertEqual(meta['specialist']['guidance'], hint)
        self.action('send', question=q, preview=meta['digest'])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0]['messages'][-1]['content'], q+'\n\n'+hint)
        self.assertNotIn(hint, str(self.app.history))
        for header, task, expected in [('', q, hint), ('/plain', q, ''),
                                       ('/frontend', q, 'Frontend design'),
                                       ('/frontend', '/plain '+q, '')]:
            messages = [dict(role='system', content=header+'\nKeep IDs.'),
                        dict(role='user', content=task)]
            result = editor.guided(dict(messages=messages), False)
            value = result['messages'][-1]['content']
            if expected:
                self.assertIn(expected, value)
            else:
                self.assertEqual(value, task)
