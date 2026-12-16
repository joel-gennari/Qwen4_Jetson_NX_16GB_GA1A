import unittest
from jetson.prefix88 import bench, preview


class Tests(unittest.TestCase):
    def test_scoped_split(self):
        source = ('            task.apply_chat_session(chat_session);\n'
                  '                    const auto last_user_pos = spans.last_user_message_pos();\n'
                  +preview.trial.ANCHOR)
        updated = preview.patch(source)
        for part in (preview.trial.ANCHOR, '>= 192','<= 2048','+ 24','+ 64', 'data.at("ga1a_live") == true'):
            self.assertIn(part,updated)
        with self.assertRaises(ValueError):
            preview.patch(source+source)

    def test_unchanged_repeats(self):
        rows = list(bench.prompts())
        for i in (0,6,12):
            self.assertEqual(rows[i+3][2:],rows[i+4][2:])
            self.assertFalse(rows[i][-1])
            self.assertTrue(rows[i+1][-1])
            self.assertNotEqual(rows[i+1][3],rows[i+2][3])

    def test_saved_comparison_requires_all_matching_replies(self):
        from contextlib import redirect_stdout
        from io import StringIO
        import json
        from pathlib import Path
        from jetson.prefix88.report import compare

        path = Path(__file__).parents[2]/'results/2026-12-16/lab-88/rows.jsonl'
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        with redirect_stdout(StringIO()):
            compare(rows)
        with self.assertRaises(ValueError):
            compare(rows[:-1])
        with self.assertRaises(ValueError):
            compare(rows[:-1] + [dict(rows[-1], digest='changed')])
