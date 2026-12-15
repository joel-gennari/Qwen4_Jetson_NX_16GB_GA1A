import json
import unittest

from quality.distill64 import workflow as base
from quality.long65 import breakdown, diagnostic, trial


class ReviewTests(unittest.TestCase):
    def test_review(self):
        counts = breakdown.by_type()
        self.assertEqual(counts, json.loads((trial.OUT/'by-type.json').read_text()))
        for row in counts.values():
            self.assertEqual(row['n'], row['direct'] + row['delivery'] + row['content'])
        self.assertEqual(sum(row['n'] for row in counts.values()), 20)

    def test_controlled_edits(self):
        messages = base.attach(base.attach(base.single('choose code'), 'data'), 'data')
        control = base.request(messages, 512)
        changed = diagnostic.variant(control, 'choose', 'pick')
        self.assertEqual(control['messages'], base.attach(base.attach(base.single('choose code'), 'data'), 'data'))
        self.assertEqual(diagnostic.one_copy(changed, 'data'),
                         base.request(base.attach(base.single('pick code'), 'data'), 512))
        for wrong in ('', 'absent', 'data'):
            with self.assertRaises(ValueError):
                diagnostic.variant(control, wrong, 'x')
        with self.assertRaises(ValueError):
            diagnostic.one_copy(changed, 'other')

    def test_frozen_inputs(self):
        for group in trial.GROUPS:
            data = json.loads((trial.OUT/(group+'.json')).read_text())
            self.assertEqual([r['id'] for r in data['results']], [j['id'] for j in trial.jobs(group)])
            for job, result in zip(trial.jobs(group), data['results'], strict=True):
                calls = result['calls']
                original = base.conversation(job['turns'])
                for arm, system, budget in [('direct', job['reminder'], 1536),
                                            ('interpret', base.INTERPRETER, 1024)]:
                    messages = [dict(role='system', content=system), *original]
                    request = base.request(base.attach(messages, job['fixed']), budget)
                    self.assertEqual(base.fingerprint(request), calls[arm]['prompt_sha256'])
                self.assertEqual(set(calls), {'interpret', *trial.ARMS})
                for row in calls.values():
                    self.assertTrue(row['thought'])
                    self.assertEqual(row['cache_n'], 0)
