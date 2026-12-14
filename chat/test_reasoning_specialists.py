"""Route and delivery checks using synthetic questions, no inference or code execution."""
from copy import deepcopy
import unittest
from unittest.mock import patch

import design_route
import editor
import server
import specialists
from test_clarification import mock_model, stream


CASES = {
    'math': [
        'A pump fills 14 litres in 2 minutes. How much water does it pump in 17 minutes?',
        'What is the probability that both dice show odd numbers?',
        'Calculate 25% of 720. Give the answer in the form of a decimal.',
        'How many days to finish 63 pages at 7 pages per day?',
    ],
    'algorithm': [
        'Find the least-cost path through this network.',
        'What is the shortest round trip duration through the three islands?',
        'Count the distinct permutations of six coloured tiles.',
        'Write a Python function that counts adjacent equal characters in a string.',
    ],
    'exact-text': [
        'Extract every third character from "bfcykdzu".',
        'How many vowels are there in "sailboat"?',
        'List the length of each maximal run of x in xxyyyxxxx.',
        'Reverse the letters in "cascade".',
    ],
    'constraints': [
        'Write exactly three sentences about bats, with no commas.',
        'Reply using all lowercase letters.',
        'Draft a headline. End your answer with a question mark.',
        'Write a thank-you note in the form of a poem. Use at most ten words.',
    ],
}


class Routing(unittest.TestCase):
    def test_independent_inputs(self):
        for key, prompts in CASES.items():
            for task in prompts:
                with self.subTest(task=task):
                    skill = specialists.select(task, format_hint=True, trial=True)
                    self.assertIsNotNone(skill)
                    self.assertEqual((skill['key'], skill['source']), (key, 'Automatic'))
                    self.assertEqual(skill['guidance'].count('GA1A specialist guidance'), 1)
                    self.assertIsNone(specialists.select('/plain ' + task, format_hint=True))

    def test_programming_variants(self):
        instruction = 'Implement the following Python task. Return only a complete Python solution.\n'
        for task, variant in [
                (instruction+'def twice(x):\n    """Double the input."""', 'signature'),
                (instruction+'Find the first pair with equal values. Example: pair([6,6]) == (0,1)', 'function'),
                ('Implement a function named score(items) that returns the largest item.', 'signature'),
                ('Write a function that calculates the mean of two numbers.', 'function'),
                ('Find the shortest route to the station.', 'optimization')]:
            with self.subTest(task=task):
                profile = specialists.select(task, trial=True)
                self.assertEqual(profile['key'], 'algorithm')
                self.assertEqual(profile['variant'], variant)
                for key, check in specialists.ALGORITHM_CHECKS.items():
                    self.assertEqual(key == variant, check in profile['guidance'])

    def test_promoted_guidance(self):
        for key in ['math', 'constraints']:
            for task in CASES[key]:
                self.assertIsNone(specialists.select(task))
        for key in ['exact-text', 'algorithm']:
            task = CASES[key][0]
            self.assertEqual(specialists.select(task), specialists.select(task, trial=True))
        self.assertIsNone(specialists.select('Implement a function named score(items) that returns the largest item.'))
        task = 'Write a function that calculates the mean of two numbers.'
        auto = specialists.select(task)
        self.assertEqual(auto['source'], 'Automatic')
        self.assertIn('omit backticks', auto['guidance'])
        self.assertNotEqual(auto['guidance'], specialists.select('/algorithm ' + task)['guidance'])
        req = editor.payload(dict(model='qwen4', messages=[dict(role='user', content=task)]))
        self.assertEqual(editor.guided(req, False)['messages'][0]['content'],
                         task+'\n\n'+auto['guidance'])

    def test_conservative(self):
        for task in [
                'What is the difference between a function and a method?',
                'Find the bottleneck in the main process.',
                'Write tests for the serializer.',
                'Write a function to send an email.',
                'Debug the code that counts consecutive letters.',
                'I might write a function to classify flowers.',
                'Do not calculate the probability. Explain the experiment.',
                'Calculate the odds and then design the dashboard.',
                'Review the sorting algorithm for performance issues.',
                'Explain how the characters are counted.',
                'Review this code:\n```python\ndef build(x): pass\n```',
                'Where should I put "/algorithm Find the shortest path"?',
                '> Return exactly two names, all lowercase.',
                'Check the following text.\n~~~\nCalculate the median.\n~~~',
                'Use this example: `/math Calculate 42 / 7.`',
                '/other What is the probability of heads?',
                '/math/docs', 'Build a parser for HTML']:
            with self.subTest(task=task):
                self.assertIsNone(specialists.select(task, format_hint=True, trial=True))

    def test_overrides(self):
        for key in CASES:
            for task in ('Build a dashboard.', 'Write a function to add two numbers.'):
                with self.subTest(key=key, task=task):
                    profile = specialists.select('  /'+key.upper()+'\n'+task)
                    self.assertEqual((profile['key'], profile['source']), (key, 'Manual'))
            with self.assertRaises(ValueError):
                specialists.select('/'+key)
            with self.assertRaises(ValueError):
                design_route.command('/auto-design /'+key+' Do something')


class Delivery(unittest.TestCase):
    def test_task_isolation(self):
        for key, questions in CASES.items():
            task = '/' + key + ' ' + questions[0]
            chat = server.Chat(None)
            settings = dict(question=task, mode='off', check_task=True, think='short',
                            fixed='/frontend Build a website.',
                            attachments=[dict(path='file.txt', text='/ux-writing Shorten the label.')])
            calls = []

            def post(path, body):
                if path == 'tokenize':
                    return mock_model(path, body)
                calls.append(body)
                if body.get('reasoning_budget_tokens') == 256:
                    return stream('Task: Solve\nPlan: Work through the request\nAsk: NONE')
                return stream('Synthetic answer')

            def action(op, **kwargs):
                events = []
                chat.action(dict(op=op, **settings, **kwargs), events.append)
                return events[-1]

            with self.subTest(key=key), patch.object(server, 'capacity', return_value=32768), \
                    patch.object(server, 'post', post):
                preview = action('preview')['context']
                self.assertEqual(preview['specialist']['key'], key)
                self.assertFalse(calls)
                guidance = preview['specialist']['guidance']
                ticket = action('prepare', preview=preview['digest'])['ticket']
                action('confirm', ticket=ticket)
                self.assertEqual(len(calls), 2)
                self.assertNotIn(guidance, str(calls[0]))
                answer = calls[1]['messages'][-1]['content']
                self.assertEqual(answer.count(guidance), 1)
                self.assertIn(task, answer)
                self.assertIn(settings['fixed'], answer)
                self.assertNotIn(guidance, str(chat.history))
                self.assertEqual(calls[1]['reasoning_budget_tokens'], 512)

    def test_editor_system_commands_and_cline_tools(self):
        question = 'Review this dashboard.'
        for key in CASES:
            for prefix, expected in [('', key), ('/plain ', None), ('/frontend ', 'frontend')]:
                for cline in (False, True):
                    task = prefix + question
                    messages = [
                        dict(role='system', content='\n/'+key+'\nKeep existing public APIs.'),
                        dict(role='developer', content='/design-critique\nPreserve XML.'),
                        dict(role='user', content='<task>'+task+'</task>' if cline else task)]
                    if cline:
                        messages += [dict(role='assistant', content='<read_file>note</read_file>'),
                                     dict(role='user', content='/exact-text Count the characters.')]
                    with self.subTest(key=key, prefix=prefix, cline=cline):
                        request = editor.payload(dict(model='qwen4', messages=messages))
                        original = deepcopy(request)
                        wanted = deepcopy(request)
                        if expected:
                            skill = specialists.select('/'+expected+' '+question)
                            wanted['messages'][2]['content'] += '\n\n' + skill['guidance']
                        self.assertEqual(editor.guided(request, cline), wanted)
                        self.assertEqual(request, original)
