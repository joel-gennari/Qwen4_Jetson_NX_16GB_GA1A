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

    def test_system_defaults_and_task_overrides(self):
        # Exercise the actual message shape at the editor boundary. The first system
        # line can opt in. Later instructions, examples and file results stay data.
        commands = [None, 'plain', 'design-critique', 'frontend', 'ux-writing']
        automatic = 'design-critique'
        for default in commands:
            header = '' if default is None else '/' + default + '\n'
            system = header + 'Preserve public APIs.\n/frontend\nExample only.'
            for override in commands:
                prefix = '' if override is None else '/' + override + ' '
                task = prefix + 'Review this dashboard.'
                workflow = override or default or automatic
                expected = '' if workflow == 'plain' else (
                    '\n\n' + specialists.select('/' + workflow + ' task')['guidance'])
                for path in ('plain', 'cline', 'continuation'):
                    with self.subTest(default=default, override=override, path=path):
                        content = task if path == 'plain' else '<task>' + task + '</task>'
                        messages = [
                            dict(role='system', content=system),
                            dict(role='developer', content='/ux-writing\nStay concise.'),
                            dict(role='user', content=content),
                        ]
                        if path == 'continuation':
                            messages.extend([
                                dict(role='assistant', content='<read_file>notes.txt</read_file>'),
                                dict(role='user', content='/plain\nBuild this dashboard.'),
                            ])
                        request = editor.payload(dict(model='qwen4', messages=messages))
                        original = deepcopy(request)
                        wanted = deepcopy(request)
                        wanted['messages'][2]['content'] += expected
                        result = editor.guided(request, path != 'plain')
                        self.assertEqual(result, wanted)
                        self.assertEqual(request, original)
