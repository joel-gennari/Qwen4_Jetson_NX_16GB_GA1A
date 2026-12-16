"""Cross-check the retained aggregate evidence without access to the private trace."""
import json
import unittest

from ga1a_os.baseline import RESULTS, report
from ga1a_os.trace import LOGITS
from jetson.speed71.bundle import groups

LAB = RESULTS / 'lab-83'


def records(name):
    return list(map(json.loads, (LAB / f'{name}.jsonl').read_text().splitlines()))


class ProfileTests(unittest.TestCase):
    def test_time_budget(self):
        trace = json.loads((LAB / 'trace.json').read_text())
        self.assertEqual(trace['logits_bytes'], LOGITS)
        self.assertEqual(sum(x['passes'] for x in trace['graph_launches']), 98)
        self.assertEqual(trace['passes'], 98)
        exclusive = trace['exclusive_ms_per_pass']
        self.assertAlmostEqual(sum(exclusive.values()), trace['ms_per_pass'], places=5)
        for phase, kernels in trace['kernels'].items():
            self.assertAlmostEqual(sum(k['ms_per_pass'] for k in kernels), exclusive[phase], places=5)
        target = trace['kernels']['target']
        self.assertEqual(max(target, key=lambda k: k['ms_per_pass'])['name'], 'grouped15')
        self.assertEqual(next(k['calls'] for k in target if k['name'] == 'topk_moe_cuda'), 40 * 98)
        self.assertAlmostEqual(sum(e['ms_per_pass'] for e in trace['gap_before_api_edges']),
                               exclusive['gap_before_api'], places=5)
        self.assertLess(trace['sync_overlap_ms_per_pass']['during_gaps'],
                        exclusive['gap_before_api'] + exclusive['gap_after_api_start'])

    def test_matched_answers(self):
        references = {j['task'][0]: j['expected'] for g in groups() for j in g}
        control, = records('control')
        profile, = records('profile')
        positions = records('positions')
        self.assertEqual([control['case'], profile['case']], ['stock', 'stock'])
        self.assertEqual(len({row['case'] for row in positions}), 9)
        self.assertEqual(len(positions), 9)
        for row in [control, profile, *positions]:
            expected = references[row['case']]
            for field in ('route', 'sha256', 'prompt_n', 'predicted_n', 'draft_n', 'draft_n_accepted'):
                self.assertEqual(row[field], expected[field])
            self.assertTrue(0 < row['first_s'] <= row['wall_s'])
            self.assertLess(row['prompt_ms'] + row['predicted_ms'], row['wall_s'] * 1000)
        code = [r['prefix'] for r in positions if r['route'] == 'coding']
        self.assertEqual(len(code), 6)
        self.assertTrue(all(r['proposed'] == [r['rounds']] * 4 and not r['longer_than_four'] for r in code))
        self.assertEqual(sum(r['rounds'] for r in code), report()['derived']['passes'])
        accepted = [sum(pos) for pos in zip(*(r['accepted'] for r in code), strict=True)]
        self.assertEqual(accepted, [1270, 1107, 954, 846])
        self.assertEqual(sum(accepted), report()['round72_matched']['accepted'])
        edits = [r for r in positions if r['route'] == 'edits']
        self.assertEqual(sum(r['prefix']['longer_than_four'] for r in edits), 13)
        self.assertEqual(sum(r['draft_n_accepted'] for r in edits), 516)

    def test_prompt_reuse(self):
        for size, row in zip((20000, 28000), records('context'), strict=True):
            self.assertEqual(row['size'], size)
            first, follow = row['prefix'], row['return']
            self.assertEqual((first['fresh'], first['reused'], first['generated']), (size, 0, 1))
            self.assertEqual((follow['fresh'], follow['reused'], follow['finish']), (44, size, 'stop'))
            for request in (first, follow):
                self.assertTrue(request['correct'])
                self.assertTrue(0 < request['first_s'] <= request['wall_s'])

    def test_guards(self):
        guards = json.loads((LAB / 'guards.json').read_text())
        self.assertEqual(set(guards), {'control', 'profile', 'positions_aborted', 'positions', 'context'})
        for arm, record in guards.items():
            self.assertEqual(record['completed'], arm != 'positions_aborted')
            self.assertGreater(record['samples'], 0)
            self.assertTrue(0 < record['peak_C'] < 75)
            self.assertGreaterEqual(record['min_MiB'], 1200)
