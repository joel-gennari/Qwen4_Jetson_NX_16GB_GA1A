"""Exercise collection and grading with synthetic completions only."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from quality.variants61.cases import CASES
from quality.variants61.prepare import jobs, prepare
from quality.variants61.report import QUANTS, score, summary


def completions():
    answers = {case.id: case.answer for case in CASES}
    return [dict(id=j['id'], example=j['example'], choice=answers[j['id']],
                 finish='stop', thought=True, input=300, generated=60,
                 seconds=1.5, generation_ms=1200, proposed=40, accepted=30)
            for j in jobs()]


class Report(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name)/'bundle'
        prepare(root)
        (root/'exit').write_text('0\n')
        (root/'state.before').write_text('running')
        phases = ['Startup passed '+q+suffix for suffix in ('-stock', '-boost') for q in QUANTS]
        (root/'dispatch').write_text('\n'.join(phases+['Restored chat']))
        stats = {q+suffix: dict(samples=1, peak_C=46, min_MiB=2000)
                 for q in QUANTS for suffix in ('', '-stock')}
        (root/'stats.json').write_text(json.dumps(stats))
        (root/'guard.csv').write_text('max_C,available_MiB\n46,2000\n')
        for q in QUANTS:
            self.save(q, completions())

    def save(self, quant, rows):
        (self.root/(quant+'-boost.jsonl')).write_text(
            ''.join(json.dumps(row)+'\n' for row in rows))

    def test_bundle(self):
        for line in (self.root/'inputs.sha256').read_text().splitlines():
            digest, name = line.split('  ')
            self.assertEqual(hashlib.sha256((self.root/name).read_bytes()).hexdigest(), digest)
        sent = json.loads((self.root/'jobs.json').read_text())
        self.assertEqual(len(sent), 24)
        for i, case in enumerate(CASES):
            pair = sent[2*i:2*i+2]
            self.assertEqual([j['example'] for j in pair], [bool(i % 2), not bool(i % 2)])
            for job in pair:
                self.assertEqual(set(job), {'id', 'example', 'prompt'})
                self.assertEqual(job['id'], case.id)
                self.assertEqual('Checked caller example:' in job['prompt'], job['example'])
            self.assertEqual(pair[i % 2]['prompt'], case.prompt)

    def test_diagnostic_is_separate(self):
        root = self.root.parent/'diagnostic'
        prepare(root, format_check=True)
        self.assertFalse((root/'jobs.json').exists())
        replay = json.loads((root/'format.json').read_text())
        self.assertEqual([j['id'] for j in replay], ['caption', 'ledger', 'paint', 'manifest'])
        self.assertTrue(all(j in jobs() and not j['example'] for j in replay))
        code = """from worker import shape
import json
print(json.dumps([shape(x) for x in ['', 'A', '**B**', 'C. More', 'Pick D', 'None']]))
"""
        output = subprocess.check_output([sys.executable, '-B', '-c', code], cwd=root)
        self.assertEqual(json.loads(output), ['empty', 'letter', 'decorated letter',
                         'letter with additional text', 'other text containing a letter choice',
                         'other text'])

    def test_wrapper_totals_stay_separate(self):
        rows = [dict(r, normalized=r['choice']) for r in completions()]
        rows[0]['choice'] = None
        for q in QUANTS:
            self.save(q, rows)
        data = summary(self.root)
        for q in QUANTS:
            strict = data['scores'][q]['direct']['totals']
            self.assertEqual(strict, {'pass': 11, 'format': 1})
            self.assertEqual(data['normalized_totals'][q]['direct'], {'pass': 12})
        rows[1]['normalized'] = None
        self.save(QUANTS[0], rows)
        with self.assertRaisesRegex(ValueError, 'Inconsistent'):
            summary(self.root)

    def test_paired_outcomes(self):
        rows = completions()
        rows[0]['choice'] = None
        self.save(QUANTS[0], rows)
        rows = completions()
        rows[2]['finish'] = 'length'
        rows[3]['choice'] = 'A' if rows[3]['choice'] != 'A' else 'B'
        self.save(QUANTS[1], rows)
        data = summary(self.root)
        first, second = CASES[0].id, CASES[1].id
        self.assertEqual(data['precision_changes']['direct'], dict(gained=[first], lost=[second]))
        self.assertEqual(data['example_changes'][QUANTS[0]], dict(gained=[first], lost=[]))
        a, b = (data['scores'][q] for q in QUANTS)
        self.assertEqual(a['direct']['totals'], {'pass': 11, 'format': 1})
        self.assertEqual(b['example']['totals'], {'pass': 11, 'cutoff': 1})
        self.assertEqual(b['direct']['totals'], {'pass': 11, 'wrong': 1})
        self.assertEqual(b['direct']['seconds'], 18)

    def test_reject_bad_records(self):
        rows = completions()
        for bad in (rows[:-1], rows[::-1], rows[1:]+rows[:1]):
            with self.assertRaises(ValueError):
                score(bad)
        for field, value in [('generated', -1), ('accepted', 41), ('choice', 'A.'),
                             ('seconds', float('inf')), ('example', 0), ('finish', None)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                score([dict(rows[0], **{field: value})]+rows[1:])

    def test_incomplete_trial_or_drift(self):
        for name, value in [('exit', '1'), ('dispatch', ''), ('dispatch', 'Restored chat'),
                            ('state.before', 'stopped'),
                            ('jobs.json', '[]'), ('stats.json', '{}'),
                            ('guard.csv', 'max_C,available_MiB\n50,1199\n')]:
            path = self.root/name
            original = path.read_text()
            path.write_text(value)
            with self.subTest(name=name), self.assertRaises(ValueError):
                summary(self.root)
            path.write_text(original)
        rows = completions()
        rows[0]['input'] += 1
        self.save(QUANTS[1], rows)
        with self.assertRaisesRegex(ValueError, 'Rendered token counts'):
            summary(self.root)
