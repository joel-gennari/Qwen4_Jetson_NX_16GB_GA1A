from collections import Counter
from itertools import permutations
import unittest

from quality.refinement30.cases import BANK
from quality.refinement30.prepare import ARMS, EDITED, RAW, preparation, prompt, solving


class ProtocolTests(unittest.TestCase):
    def test_design(self):
        self.assertEqual(RAW.keys(), BANK.keys())
        self.assertEqual(RAW.keys(), EDITED.keys())
        prep = preparation()
        self.assertEqual(len(prep), 24)
        self.assertEqual([arm for _, arm, _ in prep[::2]], ['rewrite', 'checklist']*6)
        notes = {(n, a): 'generated ' + a for n, a, _ in prep}
        jobs = solving(notes)
        self.assertEqual(len(jobs), 48)
        orders = [[a for _, a, _ in jobs[i:i+4]] for i in range(0, 48, 4)]
        for order in orders:
            self.assertCountEqual(order, ARMS)
        for column in zip(*orders):
            self.assertCountEqual(column, ARMS * 3)
        transitions = Counter(pair for order in orders for pair in zip(order, order[1:]))
        self.assertEqual(transitions, {pair: 3 for pair in permutations(ARMS, 2)})
        for name, arm, data in prep + jobs:
            self.assertFalse(data['cache_prompt'])
            self.assertEqual(data['temperature'], 0)
            self.assertEqual(data['seed'], 1)
            self.assertEqual(data['presence_penalty'], 1.5)
            self.assertFalse(data['chat_template_kwargs']['enable_thinking'])
            message, = data['messages']
            text = message['content']
            if text.startswith('Rewrite'):
                self.assertTrue(text.endswith(RAW[name]))
                self.assertEqual(data['max_tokens'], 160)
                self.assertNotIn('metric.py', text)
            else:
                description = {'raw': RAW[name], 'edited': EDITED[name], 'rewrite': 'generated rewrite',
                               'checklist': RAW[name] + '\n\nRequirements checklist:\ngenerated checklist'}[arm]
                self.assertEqual(text, prompt(name, description))
                self.assertEqual(data['max_tokens'], 128)
                self.assertNotIn('expected', text)
