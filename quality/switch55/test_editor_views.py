"""Offline selection at the API boundary. Exercise the real Check task and answer builder."""
import copy
import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'chat'))
import editor
import history55
from quality.switch55.confirmation import QUESTIONS


def turn(role, text):
    return dict(role=role, content=text)


class EditorViews(unittest.TestCase):
    def responses(self, messages):
        calls = []

        def post(path, body):
            self.assertEqual(path, editor.PATH)
            calls.append(copy.deepcopy(body))
            output = 'Task: Check request\nPlan: Inspect facts\nAsk: NONE' if len(calls)==1 else 'ok'
            delta = dict(content=output, reasoning_content='fixture')
            event = dict(choices=[dict(delta=delta,finish_reason='stop')])
            return io.BytesIO(b'data: '+json.dumps(event).encode()+b'\n')

        client = editor.Editor(post)
        try:
            body = dict(model='qwen4', messages=list(messages))
            reply = list(client.handle(body))
            self.assertEqual(reply[-1][1],'stop')
            self.assertEqual([c['reasoning_budget_tokens'] for c in calls],[256,512])
            return calls
        finally:
            client.close()

    def test_api_views_keep_system_current_request_and_specialist(self):
        # The two clients own the complete conversation. Only a temporary view
        # is fed to the existing editor here, never a pending decision or tool turn.
        for rule in ['Use decimal notation.', 'Use hexadecimal notation.']:
            messages = [turn('system',rule),turn('user','Review the ledger module.'),
                        turn('assistant','The ledger functions use integer input.'),
                        turn('user','What is 15 × 37?')]
            before = copy.deepcopy(messages)
            full = self.responses(messages)
            view = history55.select(messages)
            self.assertEqual(tuple(view.indices),(0,3))
            projected = self.responses(view.messages)
            for baseline, selected in zip(full,projected):
                self.assertEqual(selected['messages'], [baseline['messages'][0],baseline['messages'][-1]])
                self.assertEqual(selected['messages'][0],before[0])
                self.assertIn(before[-1]['content'],editor.text(selected['messages'][-1]))
                self.assertEqual(dict(selected,messages=[]),dict(baseline,messages=[]))
            self.assertEqual(messages,before)

    def test_stale_source_does_not_silently_replace_evidence(self):
        messages = [turn('user','Inspect the fallback function.'),
                    turn('assistant','Two implementations are present.'),
                    turn('user','What is 15 × 37?')]
        baseline = self.responses(messages)
        for flags in [dict(pending=True),dict(stale=True),
                      dict(project='new',saved_project='old',task_id='a',saved_task_id='a')]:
            view = history55.select(messages,**flags)
            self.assertEqual(view.route,'full')
            self.assertEqual(self.responses(view.messages),baseline)

    def test_explicitly_pinned_turns_keep_every_constraint(self):
        # Secondary diagnostic after scoring. Pinning the entire earlier turn
        # relies on a known constraint and gives up any savings in these pairs.
        for rule, question in QUESTIONS:
            with self.subTest(rule=rule):
                messages = [turn('user','Inspect the price formatting module.\n'+rule),
                            turn('assistant','Understood.'),turn('user',question)]
                retained = history55.select(messages,pinned=(0,))
                self.assertEqual(retained.messages,messages)
                for call in self.responses(retained.messages):
                    self.assertIn(rule,editor.text(call['messages'][0]))
