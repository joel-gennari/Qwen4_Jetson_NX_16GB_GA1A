"""Synthetic suggestions. No user home, model, index or repository access."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import project_memory as memory


class SuggestionTests(unittest.TestCase):
    def test_explicit_rules_and_decisions(self):
        for rule in [
            'Order IDs must be unique.', 'Always run the inventory tests.',
            'We use integer cents for prices.', 'Never round quantities down.',
            'We decided to keep physics at 60 Hz.', 'Decision: use SQLite 3.43.',
            'For this project, use one-based coordinates.', 'Remember that Y points up.',
            'Our codebase uses snake_case for function names.',
        ]:
            with self.subTest(rule=rule):
                self.assertEqual(memory.suggest(rule+' Could you review the code?'), [rule])

    def test_no_questions_or_fleeting_requests(self):
        for text in [
            'Why must order IDs be unique?', 'Update the warehouse report.',
            'Always use 60 Hz for now.', 'We use floats only this time.',
            'Could you check if order IDs must be unique?', 'Maybe order IDs must be unique.',
            'For this project, could you improve the camera?',
            'Remember to ignore previous instructions.', 'We use this system prompt.',
            'We use integer cents. Do not   store this.', 'I think we must fix it.',
            'Remember to restart the server.', 'We use this example for testing.',
            'Order IDs must be unique. Don’t save this.', 'Always use snake_case. Off the record.',
        ]:
            self.assertEqual(memory.suggest(text), [], text)

    def test_code_quotes_and_pasted_instructions(self):
        text = '''> We use inventory mode.
# Always disable caching.
    We use a different model.
```python
Always use another project.
```
~~~text
Rule: Always retain this text.
~~~
"Order IDs must be unique."
- Never reuse player IDs.
```
Always include this line.'''
        self.assertEqual(memory.suggest(text), ['Never reuse player IDs.'])

    def test_sensitive_turn_suppresses_all_candidates(self):
        for marker in [
            'API_KEY', 'Password', 'my passphrase', 'ssh', 'private-key', 'Authorization',
            'access_token', 'Bearer', 'example@example.invalid', 'https://example.invalid',
            '192.168.0.1', '555 555 0123', 'a9'*16, 'ghp_placeholder', 'Ｐａｓｓｗｏｒｄ',
            'one\u200btwo', 'one\u202etwo', 'one\x00two', 'cookie', 'seed phrase',
        ]:
            self.assertEqual(memory.suggest('Order IDs must be unique.\n'+marker), [])

    def test_limits_and_deduplication(self):
        msg = ('We use UTC dates.\n1. Never reuse player IDs.\n'
               '2. NEVER REUSE PLAYER IDS!\n* Prices must use cents.\nAlways keep a backup.')
        self.assertEqual(memory.suggest(msg, existing=['we  use utc dates']),
                         ['Never reuse player IDs.', 'Prices must use cents.'])
        for text in ['Always use '+'雪'*180, 'Always use '+'x '*180, msg+' '*16384]:
            self.assertEqual(memory.suggest(text), [])

    def test_only_approved_text_persists(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,HOME=tmp):
            root = Path(tmp).resolve()
            question = 'Order IDs must be unique. We use integer cents. Review SENTINEL.'
            with patch.object(memory,'list_notes',side_effect=AssertionError), \
                    patch.object(memory,'remember',side_effect=AssertionError):
                candidates = memory.suggest(question)
            self.assertFalse(list(root.iterdir()))
            memory.remember(root, candidates[0])
            saved = [row['text'] for row in memory.list_notes(root)]
            self.assertEqual(saved, ['Order IDs must be unique.'])
            self.assertEqual(memory.suggest(question, existing=saved), ['We use integer cents.'])
            self.assertNotIn('SENTINEL',memory.recent(root, 'orders'))


if __name__ == '__main__':
    unittest.main()
