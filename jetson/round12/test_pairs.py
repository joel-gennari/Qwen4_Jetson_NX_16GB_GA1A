import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from pairs import compare, extra, ORDER
from summary import summarize, references


class PairsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)
        (self.out/'exit').write_text('0')
        refs = references()
        for i, (arm, (old, new)) in enumerate(ORDER):
            rows = []
            for (key, _, limit, truth), edit in [*compare.suite([old]), *extra(new)]:
                ref = refs.get(key, refs['unique'])
                t = ref['timings'].copy()
                if truth is not None:
                    t.update(predicted_n=min(limit, 7), predicted_ms=150)
                    del t['draft_n'], t['draft_n_accepted']
                if arm == 'B':
                    t['predicted_ms'] *= .95
                rows.append(dict(case=key, timings=t, route='edits' if edit else 'coding',
                                 sha256=hashlib.sha256(ref['answer'].encode()).hexdigest(),
                                 finish=ref['finish'], reference_ast=True, correct=True,
                                 first_s=.1, total_s=t['predicted_ms']/1000+1, syntax=True))
            (self.out/f'{i}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
            (self.out/f'{i}.exit').write_text('0')
            (self.out/f'{i}.csv').write_text('max_C,available_MiB\n45,2050\n')

    def test_all(self):
        data = summarize(self.out)
        self.assertEqual(data['arms']['A']['sustained']['tokens'], 2808)
        self.assertEqual(data['arms']['B']['solves'], 3)
        self.assertTrue(data['meets_screen'])
        (self.out/'2.csv').write_text('max_C,available_MiB\n45,1810\n')
        self.assertFalse(summarize(self.out)['meets_screen'])

    def test_missing_or_invalid(self):
        file = self.out/'5.jsonl'
        rows = list(map(json.loads, file.read_text().splitlines()))
        for field, value in [('sha256','0'*64),('syntax',False),('finish','length')]:
            modified = [rows[0], dict(rows[1], **{field:value}), rows[2]]
            file.write_text(''.join(json.dumps(r)+'\n' for r in modified))
            self.assertFalse(summarize(self.out)['meets_screen'])
        file.write_text('')
        with self.assertRaises(ValueError):
            summarize(self.out)

    def test_reject_bad_fresh_measurements(self):
        file = self.out/'0.jsonl'
        raw = file.read_text()
        for field, value in [('sha256', 'a'*63), ('sha256', 'g'*64), ('sha256', None),
                             ('finish', 'error'), ('correct', 'false')]:
            with self.subTest(field=field, value=value):
                rows = list(map(json.loads, raw.splitlines()))
                rows[-2][field] = value
                file.write_text(''.join(json.dumps(r)+'\n' for r in rows))
                with self.assertRaises(ValueError):
                    summarize(self.out)

    def test_invalid_counts(self):
        file = self.out/'0.jsonl'
        raw = file.read_text()
        for index, updates in [
                (-3, dict(predicted_n=1537)), (-2, dict(predicted_n=65)),
                (-1, dict(predicted_n=641)), (-3, dict(predicted_n=3.5)),
                (-2, dict(draft_n_accepted=0)), (-2, dict(draft_n=1)),
                (-2, dict(draft_n=9, draft_n_accepted=8)),
                (0, dict(draft_n=3, draft_n_accepted=4)),
                (-3, dict(draft_n_accepted=-1)), (-3, dict(draft_n=1.5))]:
            with self.subTest(index=index, updates=updates):
                rows = list(map(json.loads, raw.splitlines()))
                rows[index]['timings'].update(updates)
                file.write_text(''.join(json.dumps(r)+'\n' for r in rows))
                with self.assertRaises(ValueError):
                    summarize(self.out)
