"""Structural and collection checks with hand-written fixtures only."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quality.decomp45.prepare import digest
from quality.plan46 import collect, extra, schedule
from quality.plan46.extension import extend
from quality.plan46.prepare import jobs, prepare
from quality.plan46.report import paired
from quality.plan46.tasks import TASKS


def trace(module, index, finish='stop'):
    rows = []

    def send(arm, stage, text, budget=512):
        rows.append((arm, stage, text, budget))
        return 'check boundary', finish

    job = jobs()[index]
    module.generate(index, job['problem'], job['external'], send, None)
    return rows


class Comparison(unittest.TestCase):
    def test_order(self):
        orders = [''.join(a for a,s,_,_ in trace(schedule,i) if s=='answer') for i in range(4)]
        for col in zip(*orders):
            self.assertCountEqual(col, 'ACFG')
        for group in (0, 1):
            self.assertCountEqual([trace(extra,i)[0][0] for i in (group,group+2)], 'JK')

    def test_budget_and_original(self):
        for i, job in enumerate(jobs()):
            rows = trace(schedule,i) + trace(extra,i)
            self.assertEqual(len(rows), 8)
            for arm, stage, text, budget in rows:
                self.assertTrue(text.startswith(job['problem']))
                self.assertEqual(budget, {'F':1024,'G':1024,'K':2048}.get(arm,512))
                if arm in 'AFK':
                    self.assertEqual(text, job['problem'])
                if arm in 'CJ' and stage == 'answer':
                    self.assertIn('Untrusted', text)
                    self.assertIn('check boundary', text)

    def test_truncated_plan_blocks_only_its_own_answer(self):
        for module, other in ((schedule,'AFG'), (extra,'K')):
            self.assertCountEqual([a for a,s,_,_ in trace(module,0,'length') if s=='answer'],other)

    def test_bundles(self):
        with TemporaryDirectory() as root:
            for fn in (prepare, extend):
                work = Path(root)/fn.__name__
                fn(work)
                self.assertEqual(json.loads((work/'jobs.json').read_text()), jobs())
                self.assertFalse((work/'cases.py').exists())
                for line in (work/'inputs.sha256').read_text().splitlines():
                    sha, path = line.split()
                    self.assertEqual(digest((work/path).read_text()), sha)

    def test_feedback(self):
        first = {(t['id'], a):dict(answer='reviewed',finish='stop') for t in TASKS for a in 'AC'}
        with patch.object(collect, 'grade', return_value=['pass']*5):
            screens = collect.screen(first)
        self.assertEqual(collect.followups(first, screens), [])
        key = TASKS[0]['id']
        screens[key]['C']['checks'] = ['pass','wrong','pass','wrong','wrong']
        job, = collect.followups(first, screens)
        (arm, text, budget), = job['requests']
        self.assertEqual((arm,budget), ('C2',1024))
        self.assertIn(json.dumps(collect.examples(key)[1:4:2]),text)
        first[key,'C']['answer'] = 'changed'
        with self.assertRaises(ValueError):
            collect.followups(first, screens)

    def test_review_refusal(self):
        with patch.object(collect, 'UNSAFE_ROTOR', digest('dummy')), patch.object(collect, 'assess') as grader:
            result = collect.safe_assess({}, 'dummy', 'stop', [None]*84)
            self.assertEqual(result['status'], 'restricted')
            self.assertEqual(result['checks'], {'unsafe-memory':84})
            grader.assert_not_called()

    def test_sign_test(self):
        self.assertEqual(paired(set(),set())['p_two_sided'],1)
        self.assertEqual(paired({'a'},set('bcdef'))['p_two_sided'],0.21875)


if __name__ == '__main__':
    unittest.main()
