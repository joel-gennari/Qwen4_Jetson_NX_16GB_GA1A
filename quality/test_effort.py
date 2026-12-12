import io
import json
import time
import unittest

from effort import trial


class Effort(unittest.TestCase):
    def test_single_setting(self):
        for phase, key in [('off', 'grammar'), ('format', 'grammar'),
                           ('penalty', 'presence_penalty'), ('effort', 'reasoning_effort')]:
            rows = list(trial.schedule(phase))
            self.assertEqual(len(set(rows)), 6)
            for (name, a), (other, b) in zip(rows[::2], rows[1::2]):
                self.assertEqual(name, other)
                one, two = (trial.payload(trial.TASKS[name], arm) for arm in (a, b))
                self.assertNotEqual(one.pop(key, None), two.pop(key, None))
                self.assertEqual(one, two)
                self.assertEqual(one.get('reasoning_budget_tokens'), None if phase == 'off' else 1536)
                self.assertEqual(one['chat_template_kwargs']['enable_thinking'], phase != 'off')
        self.assertEqual(trial.GRAMMAR, 'root ::= [ABC] [ABC] [ABC]')

    def test_stream(self):
        def parse(text, finish='stop'):
            event = dict(choices=[dict(delta=dict(reasoning_content='discard', content=text),
                                       finish_reason=finish)],
                         timings=dict(predicted_n=5, predicted_ms=100, prompt_n=55))
            row = trial.measure(io.BytesIO(b'data: ' + json.dumps(event).encode()), time.monotonic(), 'ABC')
            self.assertTrue(row['observed'])
            self.assertNotIn('discard', str(row))
            return row
        self.assertEqual(parse('ACC')['failed'], 1)
        self.assertTrue(parse(' ABC ')['solved'])
        self.assertIsNone(parse('ABC', 'length')['failed'])
        self.assertNotIn('extra', str(parse('extra')))
        with self.assertRaises(RuntimeError):
            trial.measure([], 0, 'ABC')

    def test_edit_comparisons(self):
        from effort import edit_trial
        for mode in ('penalty', 'effort'):
            rows = list(edit_trial.schedule('dev', mode))
            self.assertEqual(len(set(rows)), 6)
            self.assertEqual([rows[i ^ 1] for i in range(6)], list(edit_trial.schedule('dev', mode, True)))
        event = dict(choices=[dict(delta=dict(reasoning='discard', content='{"A":"return -(-n // size)"}'),
                                   finish_reason='stop')],
                     timings=dict(predicted_n=5, predicted_ms=100, prompt_n=55))
        result = edit_trial.score('py_batches', [b'data: ' + json.dumps(event).encode()], time.monotonic())
        self.assertTrue(result['observed'] and result['matched'])
        self.assertNotIn('return', str(result))
        self.assertNotIn('discard', str(result))

    def test_recorded_development_screen(self):
        import contextlib
        from pathlib import Path
        from effort import summarize
        root = Path(__file__).resolve().parents[1]
        folder = root / 'results/2026-12-12/lab-09'
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            summarize.main(folder)
        self.assertEqual(output.getvalue(), (folder/'summary.jsonl').read_text())
        for arm, phase in [('off', 'off'), ('full', 'penalty')]:
            control = summarize.load(folder, phase)[arm]
            isolated = folder/'sampler'/(arm + '1')
            self.assertEqual((isolated/'exit').read_text().strip(), '0')
            self.assertEqual((isolated/'routes').read_text().splitlines(), ['qwen4_route=coding'] * 3)
            records = (isolated/'requests.jsonl').read_text().splitlines()
            for original, line in zip(control, records, strict=True):
                sample = json.loads(line)
                for k in ['task', 'arm', 'patch', 'finish', 'observed', 'generated', 'prompt_tokens']:
                    self.assertEqual(original[k], sample[k])
