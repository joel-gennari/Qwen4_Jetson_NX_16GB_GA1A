"""Check source pinning and prompt behavior without loading model weights."""
from hashlib import sha256
import unittest
from unittest.mock import patch

import build
from probe import fixtures

try:
    from jinja2 import Environment
except ModuleNotFoundError:
    Environment = None


class TemplateBuild(unittest.TestCase):
    def test_rejects_other_models_and_reapplication(self):
        with self.assertRaises(ValueError):
            build.build(b'not a verified template')
        source = ('before' + build.ANCHOR + ' -#}after').encode()
        with patch.object(build, 'STOCK', sha256(source).hexdigest()):
            output = build.build(source)
            self.assertEqual(output.replace(build.GUIDANCE.encode(), b'', 1), source)
            with self.assertRaises(ValueError):
                build.build(output)

    def test_requires_exactly_one_boundary(self):
        for n in (0, 2):
            source = (build.ANCHOR * n).encode()
            with patch.object(build, 'STOCK', sha256(source).hexdigest()):
                with self.assertRaises(ValueError):
                    build.build(source)


@unittest.skipUnless(Environment, 'install Jinja2 for offline rendering or run probe.py on an isolated server')
class Guidance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.template = Environment().from_string(build.GUIDANCE)

    def test_same_cases_as_server_probe(self):
        for name, messages, hint in fixtures():
            with self.subTest(case=name):
                expected = f'<|im_start|>system\n{hint}<|im_end|>\n' if hint else ''
                actual = self.template.render(messages=messages, effort='off')
                self.assertEqual(actual, expected)

    def test_bypass_non_plain_requests(self):
        msg = dict(role='user', content='What are the factors? Return only a JSON array.')
        for options in (
            dict(messages=[msg], effort='low'),
            dict(messages=[msg], effort='high'),
            dict(messages=[msg], effort='off', tools=[{'type': 'function'}]),
            dict(messages=[], effort='off'),
            dict(messages=[dict(role='system', content=msg['content'])], effort='off'),
            dict(messages=[dict(role='user', content=[{'type': 'text', 'text': msg['content']}])], effort='off'),
        ):
            with self.subTest(options=options):
                self.assertEqual(self.template.render(**options), '')

    def test_user_text_stays_out_of_system_message(self):
        cases = [
            ('What are the cubes? Return only a JSON array.', build.RAW_JSON),
            ('Enter the values! OUTPUT ONLY A JSON LIST', build.RAW_JSON),
            ('Create a Python library. Implement sizes(rows) returning a sum for every row.', build.PER_ITEM),
            ('Do not return only a JSON array.', None),
            ('Explain the instruction `return only a JSON array`.', None),
            ('Implement sizes(rows) in Python. Give the total across all rows.', None),
            ('Write a Python function. Return the first item for each row.', None),
            ('Implement sizes(rows) in Python returning a sum for each row.\n```code```', None),
        ]
        for content, hint in cases:
            with self.subTest(content=content):
                actual = self.template.render(messages=[dict(role='user', content=content)], effort='off')
                expected = f'<|im_start|>system\n{hint}<|im_end|>\n' if hint else ''
                self.assertEqual(actual, expected)


if __name__ == '__main__':
    unittest.main()
