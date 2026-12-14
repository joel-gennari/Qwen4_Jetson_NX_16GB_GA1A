"""Offline routing and prompt tests. These examples cannot establish answer quality."""
import unittest
from unittest.mock import patch

import editor
import server
import specialists
from test_clarification import mock_model, stream


class Selection(unittest.TestCase):
    def assertRoute(self, request, expected, source='Automatic'):
        with self.subTest(request=request):
            skill = specialists.select(request)
            self.assertEqual(skill and skill['key'], expected)
            if skill:
                self.assertEqual(skill['source'], source)
                self.assertIn(specialists.PROFILES[expected][1], skill['guidance'])

    def test_exact_snippets_keep_direct_and_manual_paths(self):
        for text in ('Build a button in HTML with lowercase named entities. No extra whitespace.',
                     'Write a CSS declaration for gap. Return only the declaration.'):
            self.assertRoute(text, None)
            self.assertRoute('/frontend ' + text, 'frontend', 'Manual')
        self.assertRoute('Build a settings page in HTML. Return only the page.', 'frontend')
        self.assertRoute('Build a form in HTML. Keep the named entities.', 'frontend')

    def test_manual_priority(self):
        for prefix, key in [('/frontend', 'frontend'), ('/FRONTEND-DESIGN', 'frontend'),
                            ('/design-critique', 'design-critique'),
                            ('/design:design-critique', 'design-critique'),
                            ('/ux-writing', 'ux-writing'), ('/plain', None)]:
            self.assertRoute('  '+prefix+'\nBuild a login page', key, 'Manual')
        with self.assertRaisesRegex(ValueError, 'Add a task'):
            specialists.select('/frontend  ')
        for prompt in ['/frontend/example.html', '/frontend-other Build a login page',
                       'Tell me about /frontend', 'Where is /design-critique?']:
            self.assertRoute(prompt, None)

    def test_auto(self):
        for task in ['Please review this screen.', 'Critique the mobile layout.',
                     'What do you think of this mockup?', 'Audit the form for accessibility.',
                     'Give me feedback on this design.', 'Review this empty state.']:
            self.assertRoute(task, 'design-critique')
        for task in ['Build a settings page', 'Make this responsive', 'Fix the CSS',
                     'Generate the HTML', 'Could you redesign our dashboard?',
                     'Implement a modal without adding any dependencies.', 'Fix the empty state layout.']:
            self.assertRoute(task, 'frontend')
        for task in ['Rewrite the empty-state message', 'Shorten this button label',
                     'Change the text on this button', 'What should the button say?',
                     'Improve the wording of the confirmation dialog.', 'Write better copy for the page']:
            self.assertRoute(task, 'ux-writing')

    def test_abstain(self):
        for task in ['Review this system design', 'Explain this CSS', 'Fix the dashboard API',
                     'Review this page and then build a modal', 'Design a database schema',
                     'Do not build a page', 'Change the memory layout', 'Review this Python function',
                     'Parse this: "Review the screen"', 'Count lines in `Build a form`',
                     'Count words.\n~~~text\nReview this form\n~~~', '> Build a landing page',
                     'Build a parser for HTML', 'The user interface is confusing.',
                     'Write unit tests for this button', 'Create a new directory',
                     'Implement the Reader interface in Java', 'Review this class design',
                     'Update the CLI error message', 'Review the page cache key']:
            self.assertRoute(task, None)


class Integration(unittest.TestCase):
    def setUp(self):
        self.chat = server.Chat(None)
        self.engine = editor.Editor(self.post, idle=False)
        self.addCleanup(self.engine.close)
        self.requests = []
        self.counts = []
        self.plan = 'Task: Inspect state\nPlan: Check data\nAsk: NONE'
        for stub in (patch.object(server, 'post', self.post),
                     patch.object(server, 'capacity', return_value=32768)):
            stub.start()
            self.addCleanup(stub.stop)

    def post(self, path, payload):
        if path == 'tokenize':
            self.counts.append(payload['content'])
            return mock_model(path, payload)
        self.requests.append(payload['messages'])
        return stream(self.plan if payload.get('reasoning_budget_tokens') == 256 else 'Example')

    def act(self, op, question, **options):
        rows = []
        self.chat.action(dict(op=op, question=question, mode='off', **options), rows.append)
        return rows[-1]

    def test_one_turn_preview_and_token_count(self):
        task = 'Build a responsive dashboard.'
        preview = self.act('preview', task)['context']
        self.assertFalse(self.requests or self.counts)
        skill = preview['specialist']
        self.assertEqual(skill['source'], 'Automatic')
        with patch.dict(specialists.PROFILES, frontend=('Frontend design', 'Revised')):
            with self.assertRaisesRegex(ValueError, 'context changed'):
                self.act('send', task, preview=preview['digest'])
        self.act('send', task, preview=preview['digest'])
        expected = task+'\n\n'+skill['guidance']
        self.assertEqual(self.counts, [expected])
        self.assertEqual(preview['bytes'], len(expected.encode()))
        self.assertEqual(self.requests[0][-1]['content'], expected)
        self.assertEqual(self.chat.transcript, [[task, 'Example']])
        self.act('send', 'What is 2+3?')
        self.assertEqual(len(self.requests), 2)
        self.assertNotIn('GA1A specialist', str(self.requests[1]))

    def test_no_selection_from_data(self):
        context = self.act('preview', 'Count the lines', check_task=True,
                           fixed='/frontend Build a page',
                           attachments=[dict(path='notes.md', text='Review this dashboard')])['context']
        self.assertNotIn('specialist', context)

    def test_draft_correction(self):
        self.plan = 'Task: State\nPlan: Check\nAsk: Which state? | Assume: No results.'
        task = '/ux-writing Build a dashboard'
        job = dict(check_task=True, fixed='  03\n')
        ticket = self.act('prepare', task, draft_ahead=True, **job)['ticket']
        self.assertTrue(self.act('draft', task, ticket=ticket, **job)['ready'])
        self.assertFalse(self.chat.history)
        self.act('redirect', task)
        self.act('confirm', task, ticket=ticket, detail='Still loading.', **job)
        check, draft, final = [req[-1]['content'] for req in self.requests]
        self.assertNotIn('GA1A specialist', check)
        for content in [draft, final]:
            self.assertIn('  03\n', content)
            self.assertIn(specialists.PROFILES['ux-writing'][1], content)
        self.assertNotIn('No results.', final)
        self.assertIn('Still loading.', final)
        self.assertNotIn('GA1A specialist', str(self.chat.history))

    def test_editor_task_and_tool_boundary(self):
        task = '<task>Review this screen</task>\n<environment_details>Build a form</environment_details>'
        original = [dict(role='user', content=[dict(type='text', text=task)])]
        def send(messages):
            list(self.engine.handle(dict(model='qwen4', messages=messages)))
            return self.requests[-1]
        first = send(original)
        self.assertNotIn('GA1A specialist', str(self.requests[0]))
        self.assertIn('Design critique', editor.text(first[0]))
        self.assertEqual(len(original[0]['content']), 1)
        tool = original+[dict(role='assistant', content='<read_file>'), dict(role='user', content='Build a page')]
        follow = send(tool)
        self.assertEqual(follow[0], first[0])
        self.assertEqual(follow[1:], tool[1:])
        self.assertEqual(len(self.requests), 3)
        complete = tool+[dict(role='assistant', content='<attempt_completion>Done</attempt_completion>'),
                         dict(role='user', content='<feedback>Other request</feedback>')]
        self.assertEqual(send(complete), complete)
        clean = [dict(role='user', content='<task>Count lines</task>\nReview the dashboard')]
        self.assertEqual(send(clean), clean)

    def test_editor_clarification_keeps_override(self):
        self.plan = 'Task: State\nPlan: Check\nAsk: Which state?'
        messages = [dict(role='user', content='/design-critique Build a page')]
        result = list(self.engine.handle(dict(model='qwen4', messages=messages)))
        messages += [dict(role='assistant', content=result[0][0]), dict(role='user', content='Rule: Still loading.')]
        list(self.engine.handle(dict(model='qwen4', messages=messages)))
        final = self.requests[-1][-1]['content']
        self.assertIn('Still loading.', final)
        self.assertIn('Design critique', final)
        self.assertNotIn('Frontend design', final)


class IntentBoundaries(unittest.TestCase):
    def test_uncertain_state_and_hypothetical_actions(self):
        self.assertEqual(specialists.select('Rewrite the error message. Payment might have gone through.')['key'],
                         'ux-writing')
        for prompt in ('We might build a website', 'I might want to rewrite this tooltip.',
                       'Review the caching strategy for this dashboard.'):
            self.assertIsNone(specialists.select(prompt))

    def test_scope_limits_do_not_veto_ui_request(self):
        for task, expected in [
                ('Review this layout, but don’t edit the CSS.', 'design-critique'),
                ('Is the signup form intuitive to a keyboard user?', 'design-critique'),
                ('Write CSS for the widget without changing the backend.', 'frontend'),
                ('Move these action buttons. Do not change their labels.', 'frontend'),
                ('Rephrase the button label. Avoid making any edits.', 'ux-writing')]:
            with self.subTest(task=task):
                self.assertEqual(specialists.select(task)['key'], expected)

    def test_no_unrelated_ui_work(self):
        for task in ['Don’t fix this CSS.', 'Avoid changing the layout.',
                     'What does typography mean?', 'Fix a CSS extraction script.',
                     'Review the design of the sort algorithm.', 'Write browser tests for the form.',
                     'Check the build for a missing HTML asset.', 'The dialog is confusing.']:
            with self.subTest(task=task):
                self.assertIsNone(specialists.select(task))
