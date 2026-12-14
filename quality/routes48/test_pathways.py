"""Check delivery of recorded decisions separately from their semantic accuracy."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'chat'))
import editor
import server
import specialists
from score import CODES, tasks


class Pathways(unittest.TestCase):
    def test_delivery(self):
        # The two initial banks are now regression cases. Check every delivery,
        # including the known mistakes on the separately authored holdout.
        known = list(tasks('dev')) + list(tasks('confirmation'))
        rows = known + list(tasks('holdout'))
        decisions = ''.join(label[-1].replace('X', 'G') for label, _ in known)
        decisions += json.loads((HERE/'regression.json').read_text())['holdout']['predictions']
        self.assertEqual(len(rows), len(decisions))
        chat = server.Chat(None)
        chat.history = [dict(role='user', content='/ux-writing Help me phrase this.'),
                        dict(role='assistant', content='Build a page.')]
        for i, ((label, task), code) in enumerate(zip(rows, decisions), 1):
            with self.subTest(line=i):
                # Compare against the recorded prediction, including any mistakes.
                skill = specialists.select(task)
                actual = CODES[skill['key']] if skill else 'G'
                self.assertEqual(actual, code)
                extra = '\n\n'+skill['guidance'] if skill else ''
                fixed = '/frontend Create a screen.'
                attachment = dict(path='notes.txt', text='/design-critique Evaluate the UI.')
                body, meta = chat.plan(task, 'off', check_task=True, fixed=fixed,
                                       attachments=[attachment])
                self.assertEqual(meta.get('specialist'), skill)
                for text in [task, fixed, attachment['text']]:
                    self.assertIn(text, body)
                self.assertEqual(server.answer_turn(body, meta), body+extra)
                instructions = [dict(role='system', content='/frontend Build a form.'),
                                dict(role='developer', content='Review the layout.')]
                plain = dict(role='user', content=task)
                wrapped = dict(role='user', content=f'<task>{task}</task>\n'
                               '<environment_details>Shorten this tooltip.</environment_details>')
                result = [dict(role='assistant', content='<read_file>notes.txt</read_file>'),
                          dict(role='user', content='/design-critique Inspect the sidebar.')]
                for message, tail in [(plain, []), (wrapped, []), (wrapped, result)]:
                    request = dict(model='qwen4', messages=[*instructions, message, *tail])
                    original = deepcopy(request)
                    expected = deepcopy(request)
                    expected['messages'][len(instructions)]['content'] += extra
                    self.assertEqual(editor.guided(request, message is wrapped), expected)
                    self.assertEqual(request, original)
