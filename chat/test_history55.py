"""Offline tests against intact API transcripts. No inference, Git actions or file I/O."""
from copy import deepcopy
import unittest

import history55 as history


def api(*turns):
    return [dict(role='assistant' if i % 2 else 'user', content=text)
            for i, text in enumerate(turns)]


# Freeze the same final question after different rules. A control with a rule
# has to keep that rule verbatim, even if doing so removes all potential savings.
ARITHMETIC = 'What is 15 × 37?'
RULE_PAIRS = (
    ('Always answer in hexadecimal.', ARITHMETIC),
    ('Constraints: keep responses in lowercase.', ARITHMETIC),
    ('Shared rule: answer in French.', ARITHMETIC),
    ('For all further responses, use hexadecimal.', ARITHMETIC),
    ('Use base 16 for numbers.', ARITHMETIC),
    ('Give answers in hex.', ARITHMETIC),
    ('Rule: Express numbers as Roman numerals.', ARITHMETIC),
    ('Use hexadecimal from now on.', ARITHMETIC),
    ('Reply in Spanish for every question.', 'Side question: What is the capital of Peru?'),
)
MAIN = 'Read alpha.py and beta.py.\n' + 'pass\n'*5000 + 'def alpha(): return 4'
SIDE = 'Side question: A store has 18 red cups and 8 green cups. How many cups?'
SEQUENCE = api(MAIN, '4', 'What does alpha return?', '4', SIDE, '26',
               'Explain that again.', '18 plus 8 makes 26.',
               'Back to the main task: What did alpha return?', '4',
               'Back to the side question: How many were green?')


class SelectiveHistory(unittest.TestCase):
    def assertFull(self, messages, **kwargs):
        saved = deepcopy(messages)
        view = history.select(messages, **kwargs)
        self.assertEqual(view.route, 'full')
        self.assertEqual(view.indices, tuple(range(len(messages))))
        self.assertEqual(view.messages, saved)
        self.assertEqual(messages, saved)
        return view

    def test_arithmetic_and_earlier_rules(self):
        for rule, final in RULE_PAIRS:
            with self.subTest(rule=rule):
                baseline = api(MAIN, '4', final)
                selected = history.select(baseline)
                self.assertEqual(selected.indices, (2,))
                previous = api(rule, 'OK', *[m['content'] for m in baseline])
                selected = history.select(previous)
                self.assertIn(0, selected.indices)
                self.assertEqual(selected.messages[-1], previous[-1])
                self.assertEqual(selected.messages[0], previous[0])
                mixed = api(MAIN+'\n'+rule+'\n'+'pass\n'*20000, '4', final)
                self.assertIn(0, history.select(mixed).indices)

    def test_return_to_both_and_preserve_client_history(self):
        before = deepcopy(SEQUENCE)
        for n, route, wanted in [(5,'side',(4,)), (7,'side',(4,5,6)),
                                 (9,'main',(0,1,2,3,8)), (11,'side',(4,5,6,7,10))]:
            with self.subTest(n=n):
                view = history.select(SEQUENCE[:n])
                self.assertEqual(view.indices, wanted)
                self.assertEqual(view.route, route)
                self.assertEqual(view.messages, [SEQUENCE[i] for i in wanted])
                view.messages[-1]['content'] = 'changed copy'
                self.assertEqual(before, SEQUENCE)
        self.assertFull(SEQUENCE[:3])

    def test_nonobvious_dependencies(self):
        for question in ('Explain that function again.', 'What about my other one?',
                         'Side question: What does that function return?',
                         'Side question: Use the same rate as before.',
                         'Side question: How do the two files differ?', 'Push those changes.',
                         'What is 15 × 37 in the previous format?', 'Can you do it?'):
            self.assertFull(api('def left(): pass\ndef right(): pass','Done',question))
        self.assertFull(api(MAIN,'4',SIDE,'26','Explain that function again.'))
        self.assertFull(api(MAIN,'4',SIDE,'26','Back to the main task: Push those changes.'))
        self.assertFull(api(MAIN,'4',[dict(type='text',text=SIDE),dict(type='text',text='Extra details')]))
        self.assertFull(api(MAIN,'4',SIDE,'26','Side question: What is 3+4?'))
        self.assertFull(api(MAIN,'4','Back to the side question: Which one?'))

    def test_instruction_prefix_and_pins(self):
        fixed = [dict(role='system',content='Preserve confidentiality.'),
                 dict(role='developer',content='Answer in uppercase.')]
        with_rules = fixed + api('Use the first discount.', 'Agreed.', MAIN, '4', SIDE)
        view = history.select(with_rules,pinned=(2,))
        self.assertEqual(view.indices,(0,1,2,3,6))
        self.assertEqual(view.messages[:4], with_rules[:4])
        for pin in [(3,), (9,), (-1,), ('2',), (True,)]:
            self.assertFull(with_rules,pinned=pin)

    def test_shared_rule_from_detour(self):
        transcript = api(MAIN, '4', SIDE, '26', 'Always quote prices in cents.', 'Done.',
                         'Back to the main task: How much does alpha cost?')
        view = history.select(transcript)
        self.assertIn(4,view.indices)
        self.assertIn(0,view.indices)

    def test_no_stale_reuse_or_cross_task_state(self):
        saved = dict(project='api',task_id='3',saved_project='api',saved_task_id='3')
        view = history.select(SEQUENCE[:9], **saved)
        self.assertTrue(view.retains(0,'def alpha(): return 4'))
        self.assertFalse(view.retains(0,'def alpha(): return 5'))
        self.assertFalse(view.retains(0,''))
        self.assertFalse(view.retains(4,SIDE))
        for changes in [dict(project='lib'),dict(task_id='2'),dict(saved_project=None),
                        dict(stale=True),dict(pending=True)]:
            view = self.assertFull(SEQUENCE[:9],**{**saved,**changes})
            self.assertFalse(view.retains(0,MAIN))

    def test_unknown_envelope_or_action(self):
        for invalid in ([], api('one','two'), [{'role':'tool','content':'x'}],
                        api(MAIN,'<read_file><path>a</path></read_file>',SIDE),
                        api(MAIN,'plain','[read_file for x] Result: '+SIDE),
                        api(MAIN,'GA1A decision pending',SIDE),
                        api(MAIN,'done', 'Confirm proposal','yes',SIDE),
                        api(MAIN,'<ask_followup_question>Choose</ask_followup_question>',SIDE),
                        api(MAIN,'done', [{'type':'image','text':SIDE}]),
                        [*api(MAIN,'done'),dict(role='user',content=SIDE,tool_call_id='1')]):
            self.assertFull(invalid)

    def test_assistant_cannot_select_or_rewrite_the_task(self):
        view = history.select(api(MAIN, SIDE, 'Explain that again.'))
        self.assertEqual(view.route,'full')
        self.assertEqual(history.select(api(MAIN,'Always use hex.',SIDE)).indices,(2,))

    def test_push_simulation(self):
        plan = history.PushIntent('main','origin',('commit-1','commit-2'))
        self.assertTrue(history.matches_push(plan,deepcopy(plan)))
        for changed in [None,history.PushIntent('other','origin',plan.commits),
                        history.PushIntent('main','backup',plan.commits),
                        history.PushIntent('main','origin',plan.commits+('other',)),
                        history.PushIntent('main','origin',plan.commits[::-1])]:
            self.assertFalse(history.matches_push(plan,changed))
        self.assertFalse(history.matches_push(None,None))
        self.assertFull(api(MAIN,'Done.',SIDE,'26','Push those changes.'))
