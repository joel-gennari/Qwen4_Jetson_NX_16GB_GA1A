import json
from pathlib import Path
import unittest
from unittest.mock import patch
from quality.feedback17 import run


class Feedback(unittest.TestCase):
    def test_public_examples(self):
        allowed = json.loads(Path(run.__file__).with_name('allowed.json').read_text())
        key = json.loads(Path(run.__file__).parents[1].joinpath('repairs/key.json').read_text())
        self.assertEqual(set(allowed), set(run.TASKS))
        for name, choices in allowed.items():
            self.assertTrue(2 <= len(set(choices)) < 27)
            self.assertEqual(sum(not key[name][k] for k in choices), 1)
            self.assertEqual(run.grammar(choices).count('|'), len(choices)-1)

    def test_bounded(self):
        with patch.object(run, 'attempt', side_effect=[dict(patch='ABC'), dict(patch='AAA'),
                                                     dict(patch='BCA')]) as attempt:
            self.assertEqual(len(run.solve('py_retry', ['ABC', 'BCA'], None)), 1)
            self.assertEqual(len(run.solve('py_retry', ['ABC', 'BCA'], None)), 2)
            self.assertEqual(attempt.call_count, 3)

    def test_upfront(self):
        from quality.feedback17 import direct
        with patch.object(direct, 'attempt', return_value={'patch': 'CCC'}) as attempt:
            direct.direct('js_price', ['ABC','CCC'], None)
            self.assertEqual(attempt.call_count, 1)
            self.assertIn('0 JPY', attempt.call_args.args[0])
            self.assertNotIn('failed', attempt.call_args.args[0])
            self.assertEqual(attempt.call_args.args[1], ['ABC','CCC'])

    def test_rotation(self):
        from quality.feedback17 import direct, rotate
        from itertools import product
        for letters in product('ABC', repeat=3):
            code = ''.join(letters)
            for shift in (1, 2):
                self.assertEqual(rotate.convert(rotate.convert(code, shift), -shift), code)
        for name, task in run.TASKS.items():
            with patch.object(direct, 'attempt') as attempt:
                direct.direct(name, ['AAA', 'BBB'], None)
                self.assertEqual(rotate.rotated(name, 0), attempt.call_args.args[0])
            for shift in (1, 2):
                text = rotate.rotated(name, shift)
                self.assertTrue(text.endswith('no spaces or explanation.'))
                for slot in rotate.SLOT.findall(task):
                    for i, part in enumerate(slot.split('§')):
                        self.assertIn(rotate.convert('ABC'[i], -shift) + ': ' + part, text)

    def test_exact_fragments(self):
        from quality.feedback17 import fragments
        allowed = json.loads(Path(run.__file__).with_name('allowed.json').read_text())
        for name, codes in allowed.items():
            choices = fragments.choices(name, codes)
            self.assertEqual(sorted(choices.values()), codes)
            self.assertNotIn('', choices)
            bodies = [fragments.query(name, i, choices) for i in range(3)]
            self.assertEqual(len(set(b['grammar'] for b in bodies)), 1)
            self.assertEqual(len(set(b['messages'][0]['content'] for b in bodies)), 3)
            self.assertTrue(all(b['messages'][0]['content'].endswith(fragments.NEW) for b in bodies))
        self.assertEqual(fragments.choices('cpp_bucket', ['CCA']), {'x/w\nx%w<0\n--q': 'CCA'})

    def test_saved_replays(self):
        from quality.feedback17.report import report
        from quality.feedback17.stability import stability
        base = Path(__file__).resolve().parents[2] / 'results/2026-12-12/lab-17'
        for label in ('feedback', 'direct', 'rotate', 'fragments'):
            with self.subTest(label=label):
                ref = json.loads((base/label/'summary.json').read_text())
                replay = report if label in ('feedback', 'direct') else stability
                self.assertEqual(json.loads(json.dumps(replay(base/label))), ref)
