import json
import time
import unittest

from quality.arrays17.run import body, measure, schedule


class Stream(unittest.TestCase):
    def test_pairs(self):
        rows = list(schedule())
        self.assertEqual(len(rows), 48)
        for i in range(0, 48, 2):
            self.assertEqual(rows[i][:3], rows[i+1][:3])
            self.assertEqual(rows[i][3], 'low' if i % 4 else 'off')
            self.assertNotEqual(rows[i][3], rows[i+1][3])
        for _, _, text, mode in rows:
            d = body(text, mode)
            self.assertEqual(d['messages'], [dict(role='user', content=text)])
            self.assertEqual(d['chat_template_kwargs']['enable_thinking'], mode == 'low')
            self.assertEqual(d.get('reasoning_budget_tokens'), 1536 if mode == 'low' else None)
            self.assertFalse(d['cache_prompt'])

    def test_final_only(self):
        for answer in ['[1]', '[]', '[true]', '[1.0]', '[[1]]', 'fence', '[NaN]', '{}']:
            stream = [dict(choices=[dict(delta=dict(reasoning_content='discard'))]),
                      dict(choices=[dict(delta=dict(content=answer), finish_reason='stop')],
                           timings=dict(cache_n=0, predicted_n=8, predicted_ms=200, prompt_n=50))]
            row = measure([b'data: ' + json.dumps(s).encode() for s in stream], time.monotonic())
            self.assertEqual(row['values'], json.loads(answer) if answer in ('[1]', '[]') else None)
            self.assertTrue(row['observed'])
            self.assertNotIn('discard', str(row))
        with self.assertRaises(ValueError):
            measure([], time.monotonic())

    def test_isolated_overrides(self):
        base = body('x', 'off')
        grammar = body('x', 'grammar')
        self.assertIn('integer', grammar.pop('grammar'))
        self.assertEqual(grammar, base)
        self.assertEqual(body('x', 'zero'), dict(base, presence_penalty=0))
