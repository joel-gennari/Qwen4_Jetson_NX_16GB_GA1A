"""Reconcile the public measurements and the disjoint example set."""
import hashlib
import json
from pathlib import Path
import unittest

from quality.decomp45.compare import all_runs, OUT, compare, TASKS
from quality.decomp45.feedback import examples, bank, jobs, ALL
from quality.decomp45.outcomes import replay
from quality.decomp45.solve import correction, RULES


class Evidence(unittest.TestCase):
    def test_inputs(self):
        for manifest in OUT.glob('*.sha256'):
            for row in manifest.read_text().splitlines():
                expected, name = row.split('  ',1)
                if not name.startswith('quality/decomp45/'):
                    continue  # External dependencies can evolve after this trial.
                self.assertEqual(hashlib.sha256(Path(name).read_bytes()).hexdigest(),expected,name)

    def test_summary(self):
        measured = all_runs()
        self.assertEqual(measured,json.loads((OUT/'summary.json').read_text()))
        for group in ('first','second','pooled'):
            arms = measured[group]['arms']
            for row in arms.values():
                self.assertEqual(row['checks_passed']+sum(row['failed_checks'].values()),row['checks'])
                self.assertEqual(row['solved']+len(row['failures']),row['checks']//84)

    def test_missing_call(self):
        rows = json.loads((OUT/'first.json').read_text())['rows']
        with self.assertRaises(ValueError):
            compare(rows[1:],TASKS,'ABCDE')

    def test_examples(self):
        public = examples()
        self.assertEqual(len(public), len(ALL))
        for key,pairs in public.items():
            hidden = [args for args,_ in bank(key).cases(key)]
            for args,expected in pairs:
                self.assertNotIn(args,hidden)
                self.assertIs(type(expected),int)
        screens = {task['id']:dict(failed=[]) for task in ALL}
        self.assertEqual(jobs({},public,screens),[])
        screens['relay']['failed'] = [1,2,3]
        request, = jobs({'relay':(None,'test candidate')},public,screens)
        prompt = request['requests'][0][1]
        self.assertIn(json.dumps(public['relay'][1:3]),prompt)
        self.assertNotIn(json.dumps(public['relay'][3]),prompt)
        task = next(t['prompt'] for t in ALL if t['id']=='relay')
        raw = json.dumps(dict(task=task,implementation='test candidate',examples=public['relay'][1:3]))
        self.assertEqual(RULES+correction(raw),prompt)

    def test_conditional_results(self):
        self.assertEqual(replay(),json.loads((OUT/'outcomes.json').read_text()))
