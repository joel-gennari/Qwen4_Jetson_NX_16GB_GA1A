"""Static checks on paired valid and stale fixtures. No model or generated code execution."""
import json
import unittest
from unittest.mock import patch

from jetson.partial90 import trial


class Tests(unittest.TestCase):
    def test_valid_and_stale(self):
        items = ''.join(f'<li data-i="{i}">{v}</li>' for i,v in enumerate('Ash Bay Cove Drift Elm Glen'.split(),1))
        circles = ''.join(f'<circle r="4" cy="12" fill="silver" cx="{n}"/>' for n in (10,20,30,40,50,74))
        fixtures = {
            'html': ('<ul id="routes">'+items+'</ul>', 'Glen', 'Fern'),
            'json': (json.dumps([dict(id=i,color='green') for i in range(1,9)]), 'green', 'red'),
            'python': ('\n'.join(f'def f{i}(x): return x+{i}' for i in range(1,9))
                       +'\ndef f9(x): return x-7','x-7','x-2'),
            'csv': ('index,label\n'+'\n'.join(f'{i},'+('River' if i<15 else 'Summit')
                                              for i in range(1,19)), 'Summit', 'Harbor'),
            'svg': ('<svg>'+circles+'</svg>', '"74"', '"60"'),
            'ini': ('[mirror]\nnode1=south\n'+'\n'.join(f'node{i}=west' for i in range(2,13)),
                    'node1=south', 'node1=west'),
            'sql': ('\n'.join(f"INSERT INTO boxes (id,label) VALUES ({i},'Birch');" for i in range(1,6))
                    +"\nINSERT INTO boxes (id,label) VALUES (6,'Cedar');", 'Cedar','Oak'),
            'text': ('The tiny swan flies toward the sea.\n'*5, 'swan', 'owl'),
        }
        self.assertEqual(set(fixtures), {c[0] for c in trial.CASES})
        for name,(s,new,old) in fixtures.items():
            with self.subTest(case=name):
                self.assertTrue(trial.correct(name,s))
                self.assertFalse(trial.correct(name,s.replace(new,old,1)))
                self.assertFalse(trial.correct(name, ''))
                self.assertFalse(trial.correct(name, 'extra\n'+s))

    def test_exact_decision_protocol(self):
        self.assertEqual(trial.assemble('one\n', 'KEEP\ntwo'), ('KEEP','one\ntwo'))
        self.assertEqual(trial.assemble('one\n', 'NEW\ntwo'), ('NEW','two'))
        for reply in ('KEEP', 'KEEP\n   ', 'keep\nfoo','new\nbar','yes\nbad'):
            self.assertEqual(trial.assemble('x',reply), ('invalid',''))

    def test_native_prefix(self):
        line = 'This complete first line stays unchanged.\n'
        self.assertEqual(trial.candidate(line+'Old value\nnext\n','old','new'),line)
        self.assertEqual(trial.candidate(line,'complete','different'),'')
        self.assertEqual(trial.candidate('too short\n','any','edit'),'')

    def test_partial_line_removed_and_invalid_candidate_falls_back(self):
        line = 'The tiny swan flies toward the sea.\n'
        case = trial.CASES[-1]
        with patch.object(trial, 'idle', return_value=True), patch.object(
                trial, 'stream', side_effect=[('old\ncut','cancel'),
                                              ('KEEP\n'+line*4,'stop'),(line*5,'stop')]) as call:
            row = trial.run(case, 'B')
            self.assertEqual(call.call_args_list[1].args[0][1]['content'],'old\n')
            self.assertEqual(len(call.call_args_list[-1].args[0]),1)
            self.assertFalse(row['first_ok'])
            self.assertEqual(row['saved'],0)
            self.assertTrue(row['ok'] and row['fallback'])

    def test_incomplete_line_and_finished_response_are_ineligible(self):
        for response in [('cut','cancel'),('done\n','stop')]:
            with patch.object(trial, 'idle', return_value=True), patch.object(
                    trial, 'stream', side_effect=[response, ('','length')]) as call:
                row = trial.run(trial.CASES[0],'B')
                self.assertFalse(row['ok'])
                self.assertEqual(row['decision'],'ineligible')
                self.assertEqual(call.call_count,2)

    def test_changed_override_can_invalidate_unchanged_words(self):
        case = trial.CASES[5]
        stale = '[mirror]\nnode1=west\nnode2=west\n'
        tail = '\n'.join(f'node{i}=west' for i in range(3,13))
        clean = stale.replace('node1=west','node1=south')+tail
        with patch.object(trial, 'idle', return_value=True), patch.object(
                trial, 'stream', side_effect=[(stale,'cancel'),(tail,'stop'),(clean,'stop')]) as call:
            row = trial.run(case, 'B', native=True)
            self.assertEqual(call.call_args_list[1].args[0][-1]['content'],stale)
            self.assertFalse(row['first_ok'])
            self.assertTrue(row['ok'] and row['fallback'])
            self.assertEqual(row['saved'],0)

    def test_records_require_complete_pairs(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from pathlib import Path
        from jetson.partial90.report import report
        root = Path(__file__).resolve().parents[2]/'results/2026-12-16/lab-90'
        for path in ('decision.jsonl','native.jsonl'):
            rows = list(map(json.loads,(root/path).read_text().splitlines()))
            with redirect_stdout(StringIO()):
                report(rows)
            with self.assertRaises(ValueError):
                report(rows[:-1])
            with self.assertRaises(ValueError):
                report([dict(rows[0],cancelled=False),*rows[1:]])
