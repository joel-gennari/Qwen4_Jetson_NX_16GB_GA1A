import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from analyze import summarize
from trial import ORDER, cases, settings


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
