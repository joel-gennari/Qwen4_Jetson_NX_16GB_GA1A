"""Check release measurements and staging without model access."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from quality.refine56 import client, prepare, report
from quality.refine56.test_trial import Synthetic


class Evidence(unittest.TestCase):
    def test_isolated_launcher(self):
        with tempfile.TemporaryDirectory() as work:
            out = Path(work)/'bundle'
            prepare.prepare(out)
            for line in (out/'inputs.sha256').read_text().splitlines():
                checksum, name = line.split('  ')
                self.assertEqual(checksum, hashlib.sha256((out/name).read_bytes()).hexdigest())
            self.assertEqual((out/'run').read_bytes(),
                             (Path('jetson/snapshot52/run')).read_bytes())
            self.assertEqual((out/'worker.py').read_bytes(),
                             (Path('jetson/switch55/worker.py')).read_bytes())
            subprocess.run(['python3','-B',out/'client.py','--help'],check=True,
                           cwd=work,capture_output=True)
            with self.assertRaises(FileExistsError):
                prepare.prepare(out)

    def test_full_fixture(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            server = Synthetic(root,None)
            lab = client.Trial(root,server)
            with patch.object(client.tasks, 'evaluate',return_value={}):
                lab.run(False)
            self.assertEqual([r['case'] for r in lab.report['runs']], [0,0,1,1,2,2,3,3])
            for run in lab.report['runs']:
                expected = 25000 if run['case'] else 1024
                self.assertEqual(run['steps']['initial']['calls'][0]['fresh'],expected)
                self.assertEqual(run['steps']['direct']['calls'][0]['reused'],expected)
                self.assertEqual(run['steps']['combined']['calls'][0]['reused']>0,
                                 run['arm']=='local')

    def test_clear_independent_and_ambiguous_paths(self):
        # A known separate question goes straight to the solver. A clear
        # continuation carries its own transcript. Neither uses a vote.
        text = client.slot.turn
        first = [text('user','Project version is 2.'),text('assistant','OK')]
        for query, histories, expected in [
            ('What is 4 + 2?', [], 6), ('What version?', first, 2),
        ]:
            with self.subTest(query=query):
                lab = client.Trial(Path('unused'))
                calls = []
                def answer(view, limit, rows, cache):
                    calls.append(list(view))
                    rows.append(dict(finish='length', generated=1, first_s=0., wall_s=0.))
                    return str(expected)
                messages = histories+[text('user',query)]
                with patch.object(lab,'call',answer):
                    row, _ = lab.turn(messages, {}, 'model', None, expected, False)
                self.assertEqual(calls,[histories+[text('user',query)]])
                self.assertEqual(row['grade'],'pass')
        messages = first+[text('user','Which one?')]
        def ambiguous(view, limit, rows, cache):
            rows.append(dict(finish='length', generated=1))
            return '4'
        with patch.object(lab,'call',ambiguous):
            row, _ = lab.turn(messages, {'main':(0, ('Project version is 2.',))},
                              'model','main',2,False)
        self.assertEqual(row['grade'],'clarify')
        self.assertEqual(len(row['calls']),1)
        self.assertTrue(messages[-1]['content'].endswith('?'))

    def test_saved_evidence_and_incomplete_comparison(self):
        full, smoke, summary = [json.loads((report.ROOT/name).read_text())
                                for name in ('full.json','smoke.json','summary.json')]
        self.assertEqual(report.compare(full,smoke),summary)
        self.assertEqual(summary['history']['local']['grades']['pass'],21)
        self.assertEqual(summary['constraints']['model']['missed_evidence'],5)
        self.assertEqual(summary['wording']['notes']['gained'],['serial'])
        full['repairs'].pop()
        with self.assertRaises(ValueError):
            report.compare(full,smoke)

    def test_repeated_cap(self):
        full, repeat, summary = [json.loads((report.ROOT/name).read_text())
                                for name in ('full.json','budget.json','budget-summary.json')]
        self.assertEqual(report.budget(repeat,full),summary)
        grades = [(a['grade'],b['grade']) for a,b in zip(full['repairs'],repeat['repairs'])]
        self.assertEqual(grades.count(('cutoff','format')),12)
        self.assertEqual(grades.count(('cutoff','cutoff')),5)
        self.assertTrue(all(a==b or (a,b)==('cutoff','format') for a,b in grades))
