"""Check eligibility, matching with Round 48, scoring and prompt-only staging."""
import json
from pathlib import Path
import tempfile
import unittest

from quality.replay50 import replay


class Replay(unittest.TestCase):
    def test_matches_originals(self):
        base = replay.HERE.parents[1]/'results/2026-12-14/lab-48'
        original = [r for name in ('quiz', 'tour', 'extra')
                    for r in json.loads((base/(name+'.json')).read_text())['rows']
                    if r['arm'] == 'short']
        self.assertEqual([r['prompt_sha256'] for r in original],
                         [replay.digest(c['prompt']) for c in replay.cases()])
        self.assertEqual(sum(r['correct'] for r in original), 0)
        self.assertEqual([replay.grade(c, c['answer']) for c in replay.cases()],
                         ['pass']*4+['miss'])

    def test_format(self):
        number, _, _, _, lengths = replay.cases()
        self.assertEqual(replay.grade(number, ' 312\n'), 'pass')
        self.assertEqual(replay.grade(number, '**312**'), 'wrapper')
        self.assertEqual(replay.grade(number, '314 or 312'), 'miss')
        self.assertEqual(replay.grade(number, None), 'missing')
        spaced = replay.reference(lengths).replace(',', ', ')
        self.assertEqual(replay.grade(lengths, spaced), 'pass')
        self.assertEqual(replay.grade(lengths, spaced+', 0'), 'miss')
        self.assertEqual(replay.shape(lengths, spaced+', 0'), '8 runs')
        self.assertEqual(replay.shape(number, '**312**'), 'other format')
        self.assertEqual(replay.shape(replay.cases()[3], 'abcdef'), '6 letters')

    def test_probability_requires_reduction(self):
        doors = replay.cases()[2]
        self.assertEqual(replay.grade(doors, '2/3'), 'pass')
        self.assertEqual(replay.grade(doors, '6/9'), 'unreduced')
        for bad in ('6/0', '6/13', '6/9 or 2/3', '6/9.'):
            self.assertEqual(replay.grade(doors, bad), 'miss')

    def test_staging(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)/'batch'
            replay.prepare(root)
            jobs = json.loads((root/'jobs.json').read_text())
            self.assertEqual(len(jobs), 10)
            self.assertTrue(all(set(j) == {'id', 'arm', 'question'} for j in jobs))
            self.assertEqual([(j['id'], j['arm']) for j in jobs],
                             [(c['seed'], arm) for i, c in enumerate(replay.cases())
                              for arm in (['local', 'auto'] if i%2 == 0 else ['auto', 'local'])])
            with self.assertRaises(FileNotFoundError):
                replay.report(root)

    def test_published_replay(self):
        record = replay.HERE.parents[1]/'results/2026-12-14/lab-50/replay.json'
        data = json.loads(record.read_text())
        self.assertLess(data['guard']['max_C'], 75)
        self.assertGreaterEqual(data['guard']['min_MiB'], 1200)
        rows = data['rows']
        self.assertEqual(len(rows), len(replay.jobs()))
        for row, job in zip(rows, replay.jobs()):
            self.assertEqual((row['id'], row['arm'], row['prompt_sha256']),
                             (job['id'], job['arm'], replay.digest(job['question'])))
            self.assertEqual(row['calls'], 5 if job['arm'] == 'auto' else 3)
            self.assertTrue(row['thought'])
            self.assertEqual((row['selected'], row['finish']), ('general', 'stop'))
            expected = 'unreduced' if row['id'] == 4812 and row['arm'] == 'auto' else 'miss'
            self.assertEqual(row['first'], expected)
            cutoff = row['id'] == 4813 and row['arm'] == 'auto'
            self.assertEqual(row['review'] == 'cutoff', cutoff)
            self.assertEqual(row['second'], 'missing' if cutoff else expected)
