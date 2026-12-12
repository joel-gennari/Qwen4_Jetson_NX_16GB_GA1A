import hashlib
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from analyze import summarize
from trial import ORDER, cases, settings, trial


def fixture(out, mode):
    (out/'mode').write_text(mode)
    (out/'exit').write_text('0')
    for i, (arm, pair) in enumerate(ORDER):
        (out/f'{i}.exit').write_text('0')
        (out/f'{i}.csv').write_text('max_C,available_MiB\n49,2126\n')
        records = []
        gpu, cutoff = settings(mode,arm)
        for (name, _, limit, _), edit in cases(pair):
            t = dict(predicted_n=min(limit,100), predicted_ms=2000 if arm=='B' else 2200,
                     prompt_n=50,cache_n=0,draft_n=39 if cutoff else 40,draft_n_accepted=30)
            row = dict(case=name, correct=True, route='edits' if edit else 'coding',
                       arm=arm,depth=4,min_prob=cutoff,gpu=gpu, syntax=True, reference_ast=True,
                       timings=t, total_s=t['predicted_ms']/1000+1, first_s=1, finish='stop',
                       sha256=hashlib.sha256((name+str(cutoff)).encode()).hexdigest())
            records.append(json.dumps(row)+'\n')
        (out/f'{i}.jsonl').write_text(''.join(records))


class DepthFour(unittest.TestCase):
    def test_kernel(self):
        with tempfile.TemporaryDirectory() as path:
            out = Path(path)
            fixture(out,'kernel')
            result = summarize(out)
            self.assertTrue(result['meets_screen'])
            self.assertTrue(result['both_long_rates_at_50'])
            self.assertEqual(result['arms']['B']['sustained']['acceptance'],.75)
            self.assertEqual(result['arms']['A']['coding']['tokens'],600)
            self.assertEqual(result['changed_cases'],[])
            (out/'0.csv').write_text('max_C,available_MiB\n49,1849\n')
            self.assertFalse(summarize(out)['meets_screen'])
            raw = (out/'0.jsonl').read_text()
            for before, after in [('stop','length'), ('"depth": 4','"depth": 3'),
                                  ('"cache_n": 0','"cache_n": 1'), ('"first_s": 1','"first_s": -1')]:
                (out/'0.jsonl').write_text(raw.replace(before,after,1))
                with self.assertRaises(ValueError):
                    summarize(out)

    def test_invalid_counters(self):
        with tempfile.TemporaryDirectory() as path:
            out = Path(path)
            fixture(out,'combined')
            path = out/'2.jsonl'
            raw = path.read_text()
            for replacement in ['"draft_n": 40', '"draft_n_accepted": 30',
                                '"draft_n": 120, "draft_n_accepted": 101',
                                '"draft_n": 40.5, "draft_n_accepted": 30',
                                '"draft_n": 0, "draft_n_accepted": 0']:
                path.write_text(raw.replace('"draft_n": 40, "draft_n_accepted": 30', replacement, 1))
                with self.assertRaisesRegex(ValueError,'Invalid row'):
                    summarize(out)

    def test_combined(self):
        self.assertEqual(settings('combined','A'), ('five12/five',None))
        self.assertEqual(settings('combined','B'), ('verify13/combined',None))
        with tempfile.TemporaryDirectory() as path:
            out = Path(path)
            fixture(out,'combined')
            result = summarize(out)
            self.assertTrue(result['meets_screen'])
            self.assertFalse(result['changed_proposals'])
            self.assertEqual(result['changed_cases'],[])
            # In the middle pair the candidate runs first.
            candidate = out/'2.jsonl'
            raw = candidate.read_text()
            for before, after in [('"draft_n": 40','"draft_n": 42'),
                                  ('"draft_n_accepted": 30','"draft_n_accepted": 27'),
                                  ('"correct": true','"correct": false'),
                                  ('"finish": "stop"','"finish": "length"')]:
                candidate.write_text(raw.replace(before,after,1))
                with self.assertRaisesRegex(ValueError,'CUDA parity failure'):
                    summarize(out)
            candidate.write_text(raw.replace('verify13/combined','five12/five'))
            with self.assertRaisesRegex(ValueError,'Invalid row'):
                summarize(out)
            candidate.write_text(raw)
            (out/'2.csv').write_text('max_C,available_MiB\n49,1849\n')
            self.assertFalse(summarize(out)['meets_screen'])

    def test_stack(self):
        self.assertEqual(settings('stack','A'), ('five12/five',None))
        self.assertEqual(settings('stack','B'), ('iq13/full',None))
        with tempfile.TemporaryDirectory() as path:
            out = Path(path)
            fixture(out,'stack')
            self.assertTrue(summarize(out)['meets_screen'])
            record = out/'5.jsonl'
            record.write_text(record.read_text().replace('"correct": true','"correct": false',1))
            with self.assertRaisesRegex(ValueError,'CUDA parity failure'):
                summarize(out)

    def test_paired(self):
        self.assertEqual(settings('paired','A'), ('iq13/full',None))
        self.assertEqual(settings('paired','B'), ('down14/full',None))
        with tempfile.TemporaryDirectory() as path:
            out = Path(path)
            fixture(out,'paired')
            self.assertTrue(summarize(out)['meets_screen'])
            record = out/'3.jsonl'
            record.write_text(record.read_text().replace('"draft_n": 40','"draft_n": 44',1))
            with self.assertRaisesRegex(ValueError,'CUDA parity failure'):
                summarize(out)

    def test_reuse(self):
        self.assertEqual(settings('reuse','A'), ('iq13/full',None))
        self.assertEqual(settings('reuse','B'), ('group15/full',None))
        with tempfile.TemporaryDirectory() as path:
            out = Path(path)
            fixture(out,'reuse')
            self.assertTrue(summarize(out)['meets_screen'])
            record = out/'1.jsonl'
            record.write_text(record.read_text().replace('"reference_ast": true','"reference_ast": false'))
            with self.assertRaisesRegex(ValueError,'CUDA parity failure'):
                summarize(out)

    def test_confidence(self):
        with tempfile.TemporaryDirectory() as path:
            out = Path(path)
            fixture(out,'confidence')
            self.assertTrue(summarize(out)['meets_screen'])
            self.assertEqual(len(summarize(out)['changed_cases']),18)
            control = out/'1.jsonl'
            control.write_text(control.read_text().replace('"correct": true','"correct": false'))
            self.assertFalse(summarize(out)['meets_screen'])
            (out/'5.csv').write_text('max_C,available_MiB\n75,2400\n')
            with self.assertRaises(ValueError):
                summarize(out)

    def test_combined_stops_on_first_mismatch_in_reverse_pair(self):
        with tempfile.TemporaryDirectory() as path:
            out = Path(path)
            fixture(out,'combined')
            log = out/'3.server.log'
            log.touch()
            row = json.loads((out/'2.jsonl').read_text().splitlines()[0])

            def generate(port,task,repeat):
                log.write_text('qwen4_route=coding\n')
                return dict(row, answer='def different(): pass')

            def run(output,index,**kw):
                self.assertEqual(kw['depth'],4)
                self.assertIsNone(kw['min_prob'])
                self.assertEqual(kw['libraries'],{'A':'five12/five'})
                kw['measure'](log,ORDER[index][1])

            with patch('bench.generate',side_effect=generate) as request, \
                    patch('compare.trial',side_effect=run), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(ValueError,'CUDA parity failure on tiles'):
                    trial(out,3)
                request.assert_called_once()
