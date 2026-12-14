"""Synthetic fixture checks. No inference or execution of solutions."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quality.bench51 import score


class ScoreTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.export = self.work/'export'
        self.result = self.work/'result'
        self.answers = {'a': '  Text\n'}
        self.items = {'a': dict(prompt='Do this', instruction_id_list=['rule'], kwargs=[{}],
                                answer='Reason.\n#### 1,342', canonical_solution='hidden')}
        select = patch.object(score, '_select', return_value=self.items)
        select.start()
        self.addCleanup(select.stop)

    def test_numbers_and_format(self):
        for text, verdict in [('One way.\n#### 1342', 'pass'), ('#### 1,342.00', 'pass'),
                              ('#### -1342', 'wrong'), ('#### 1,342.000001', 'wrong'),
                              ('#### 1,3,42', 'parse'), ('#### 1342 USD', 'parse'),
                              ('#### 9\n#### 1342', 'parse'), ('1342', 'parse'),
                              ('#### Infinity', 'parse'), ('#### 1342\nprose', 'parse'),
                              ('The number is #### 1342', 'parse'), ('', 'parse')]:
            with self.subTest(text=text):
                self.assertEqual(score.grade_gsm('.', 'dev', {'a': text}), {'a': verdict})
        self.assertEqual(str(score._number('#### -0.375')), '-0.375')

    def test_reject_partial_or_duplicate(self):
        for responses in ({}, {'b': ''}, {'a': 0}, {'a': '', 'b': ''}):
            with self.assertRaises(ValueError):
                score.export('.', 'ifeval', 'dev', responses, self.export)
        self.assertFalse(self.export.exists())
        self.result.write_text('{"id":"a","answer":"x"}\n'*2)
        with self.assertRaises(ValueError):
            score._answers(self.result)
        with self.assertRaises(ValueError):
            score.export('.', 'ifeval', 'dev', self.answers, Path(__file__).parent)

    def test_ifeval_roundtrip(self):
        dest = score.export('.', 'ifeval', 'dev', self.answers, self.export)
        self.assertEqual(dest, score.export('.', 'ifeval', 'dev', self.answers, self.export))
        with self.assertRaises(FileExistsError):
            score.export('.', 'ifeval', 'dev', {'a': 'modified'}, self.export)
        item = json.loads((dest/'responses.jsonl').read_bytes())
        self.assertEqual(item, dict(prompt='Do this', response=self.answers['a']))
        item.update(instruction_id_list=['rule'], follow_instruction_list=[True],
                    follow_all_instructions=True)
        self.result.write_bytes(score._jsonl([item]))
        self.assertEqual(score.collect('.', 'ifeval', 'dev', self.answers, self.result),
                         {'a': 'pass'})
        for field in ('response', 'prompt', 'instruction_id_list', 'follow_all_instructions'):
            self.result.write_bytes(score._jsonl([{**item, field: 'stale'}]))
            with self.assertRaises(ValueError):
                score.collect('.', 'ifeval', 'dev', self.answers, self.result)

    def test_code_roundtrip(self):
        for name in ('humaneval', 'mbpp'):
            dest = score.export('.', name, 'dev', self.answers, self.work/name)
            item = json.loads((dest/'samples.jsonl').read_bytes())
            self.assertEqual(item, dict(task_id='a', solution=self.answers['a']))
            self.assertEqual(json.loads((dest/'input.jsonl').read_bytes()), self.items['a'])
            item.update(base_status='pass', plus_status='fail')
            self.result.write_text(json.dumps({'eval': {'a': [item]}}))
            self.assertEqual(score.collect('.', name, 'dev', self.answers, self.result),
                             {'a': 'wrong'})
            item['plus_status'] = 'pass'
            self.result.write_text(json.dumps({'eval': {'a': [item]}}))
            self.assertEqual(score.collect('.', name, 'dev', self.answers, self.result),
                             {'a': 'pass'})
            with self.assertRaises(ValueError):
                score.collect('.', name, 'dev', {'a': 'changed'}, self.result)
