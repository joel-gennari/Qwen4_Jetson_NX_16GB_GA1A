"""Synthetic envelope checks, runnable without the Cline installation."""
import unittest

from quality.cline55 import check


def message(role, *parts):
    return dict(role=role, content=[dict(type='text', text=s) for s in parts])


def fixture():
    messages = [message('system', 'File reader'), message('user', '<task>'+check.QUESTIONS[0]+'</task>')]
    calls = [messages.copy()]
    for action, (name, source) in zip(check.READS, check.FILES.items()):
        messages += [dict(role='assistant', content=action),
                     message('user', f"[read_file for '{name}'] Result:\n"+source)]
        calls.append(messages.copy())
    for prompt in check.QUESTIONS[1:]:
        last = messages[-1]
        block = f'<user_message>{prompt}</user_message>'
        messages = messages[:-1]+[dict(last, content=last['content']+[dict(type='text', text=block)])]
        calls.append(messages)
    turns = [dict(stale=k == len(check.QUESTIONS)-1, ui_answers=k+1) for k in range(len(check.QUESTIONS))]
    scope = dict(project='one', task_id='42', saved_project='one', saved_task_id='42')
    return calls, turns, scope


class Boundaries(unittest.TestCase):
    def test_merged_cannot_be_split(self):
        report = check.analyse(*fixture())
        self.assertEqual(report['requests'], 8)
        for k, row in enumerate(report['turns']):
            self.assertEqual(row['full_bytes'], row['selected_bytes'])
            self.assertEqual(row['prompts'], k+1)
            self.assertEqual(row['ui_answers'], k+1)
            self.assertEqual(row['prior_answers'], 0)
        self.assertEqual(report['turns'][-1]['reason'], 'stale')

    def test_missing_tool_is_detected(self):
        calls, turns, scope = fixture()
        calls[-1] = calls[-1][:2]+calls[-1][4:]
        with self.assertRaisesRegex(RuntimeError, 'Unexpected file result'):
            check.analyse(calls, turns, scope)

    def test_missing_ui_history_is_detected(self):
        calls, turns, scope = fixture()
        turns[3]['ui_answers'] = 1
        with self.assertRaisesRegex(RuntimeError, 'Missing visible completion'):
            check.analyse(calls, turns, scope)
