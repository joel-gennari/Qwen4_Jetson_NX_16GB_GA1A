"""Test the prompt freeze and check independent implementations in the restricted worker."""
import json
from pathlib import Path
import unittest

from ga1a_os.ista_harness import ista_message
from quality.ista110.test_repairs import helper_inputs
from quality.ista134 import cases, tasks
from quality.repair62.evaluate import check


SOLUTIONS = {
    'pulse_ring': """    now = list(states)
    for step in range(rounds):
        after = now[:]
        for i, v in enumerate(now):
            want = (v + 1) % 3
            if now[i-1] == want or now[(i+1) % len(now)] == want:
                after[i] = want
        now = after
    return now""",
    'divide_cents': """    total = sum(weights)
    values = [w * cents // total for w in weights]
    order = sorted(range(len(values)), key=lambda i: -(weights[i] * cents % total))
    for i in order[:cents-sum(values)]:
        values[i] += 1
    return values""",
    'pass_price': """    sequence = sorted(set(days))
    costs = [0]
    for day in sequence:
        first = sum(d <= day - 3 for d in sequence)
        costs.append(min(costs[-1]+2, costs[first]+5))
    return costs[-1]""",
    'dial_target': """    result = []
    for i in range(size):
        cost = sum(min(abs(i-m), size-abs(i-m)) for m in marks)
        if not result or cost < result[1]:
            result = [i, cost]
    return result""",
    'relay_ends': """    at = {0}
    for i in range(hops):
        at = {b for a, b in edges if a in at}
    return sorted(at)""",
    'roll_count': """    ways = [1] + [0]*goal
    for sides_count in sides:
        ways = [sum(ways[max(0, x-sides_count):x]) for x in range(goal+1)]
    return ways[goal]"""
}


class FreshRepairs(unittest.TestCase):
    def test_frozen_one_example(self):
        bank = cases()
        self.assertEqual(set(bank), set(SOLUTIONS))
        self.assertEqual(len(bank), 6)
        for case, job in zip(bank.values(), tasks(), strict=True):
            with self.subTest(name=case.id):
                self.assertEqual(case.prompt.count('Checked example:'), 1)
                self.assertEqual(job, dict(name=case.id, arm='guided512', kind='repair',
                                           prompt=ista_message(case.prompt), budget=512, limit=1024))
                self.assertIn('GA1A specialist guidance', job['prompt'])

    def test_disjoint(self):
        for case in cases().values():
            with self.subTest(name=case.id):
                keys = [json.dumps(args) for args, _ in case.checks]
                keys.extend(json.dumps(helper_inputs(case, args))
                            for args, _ in [case.example] + case.caller_checks)
                self.assertEqual(len(keys), len(set(keys)))
                self.assertGreater(len(case.caller_checks), 100)

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Restricted Mac grader')
    def test_references_and_defects(self):
        for case in cases().values():
            with self.subTest(name=case.id):
                src = case.signature + '\n' + SOLUTIONS[case.id]
                result = check(case, dict(answer=src, finish='stop'), islower_check=True)
                self.assertTrue(result['solved'], result)
                broken = check(case, dict(answer=case.broken, finish='stop'), islower_check=True)
                self.assertTrue(broken['example'], broken)
                for name in ('unit', 'caller'):
                    self.assertGreater(broken[name].get('wrong', 0), 0, broken)
