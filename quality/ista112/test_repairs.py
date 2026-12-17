"""Validate authored answers and false positives in the restricted worker only."""
from dataclasses import replace
import json
from pathlib import Path
import unittest

from quality.ista110.repairs import DEV, HOLDOUT, Repair
from quality.ista110.test_repairs import helper_inputs
from quality.ista112.repairs import CASES
from quality.repair62.evaluate import check


REFERENCES = {
    'cache_misses': """    cached = set()
    out = []
    for start, count in ops:
        n = 0
        for p in range(start // size, (start + abs(count) - 1) // size + 1):
            if count < 0:
                cached.discard(p)
            elif p not in cached:
                cached.add(p)
                n += 1
        if count > 0:
            out.append(n)
    return out""",

    'stock_batches': """    levels = [2, 2]
    rejected = []
    for i, batch in enumerate(batches):
        trial = levels[:]
        for k, d in batch:
            trial[k] += d
            if trial[k] < 0:
                rejected.append(i)
                break
        else:
            levels = trial
    return [levels, rejected]""",

    'led_strip': """    strip = ['.'] * width
    cursor = 0
    for shift, text in ops:
        cursor = (cursor + shift) % width
        for i, c in enumerate(text):
            strip[(cursor + i) % width] = c
    return ''.join(strip)""",

    'highlight': """    best = None
    result = []
    for i in range(len(frames)):
        score = cuts = 0
        for j in range(i, min(len(frames), i+limit)):
            score += frames[j][1]
            if i < j and frames[j][0] != frames[j-1][0]:
                cuts += 1
                score -= 2
            rank = (score, -cuts, i-j, -i)
            if best is None or rank > best:
                best = rank
                result = [i, j+1]
    return result""",

    'migration_order': """    done = []
    while len(done) < count:
        for job in range(count):
            if job not in done and all(a in done for a, b in edges if b == job):
                done.append(job)
                break
        else:
            break
    return done""",

    'offer_fills': """    offers = []
    sold = []
    for price, qty in orders:
        if qty > 0:
            offers.append((price, len(sold), qty))
            sold.append(0)
        else:
            for cost, i, total in sorted(offers):
                if cost > price or qty == 0:
                    break
                n = min(total - sold[i], -qty)
                sold[i] += n
                qty += n
    return sold""",
}


class HeldOutRepairs(unittest.TestCase):
    def test_disjoint_banks(self):
        from jetson.ista96.repairs import CASES as r96
        from quality.repair62.cases import CASES as r62
        self.assertEqual(len(CASES), 6)
        self.assertEqual({c.name for c in CASES}, set(REFERENCES))
        self.assertTrue(set(REFERENCES).isdisjoint(c.name for c in [*DEV, *HOLDOUT, *r96, *r62]))
        for c in CASES:
            with self.subTest(case=c.id):
                self.assertIsInstance(c, Repair)
                self.assertEqual(c.prompt, replace(c, checks=[], caller_checks=[]).prompt)
                self.assertEqual(c.prompt.count('Checked example:'), 1)
                self.assertEqual(c.prompt.count(c.broken), 1)
                self.assertNotIn(REFERENCES[c.id], c.prompt)
                self.assertLess(len(c.prompt), 1450)
                unit = {json.dumps(args) for args, _ in c.checks}
                calls = {json.dumps(helper_inputs(c, a)) for a, _ in c.caller_checks}
                self.assertEqual(len(unit), len(c.checks))
                self.assertEqual(len(calls), len(c.caller_checks))
                self.assertTrue(unit.isdisjoint(calls))
                self.assertNotIn(json.dumps(helper_inputs(c, c.example[0])), unit | calls)
                self.assertGreater(len(unit), 400)
                self.assertGreater(len(calls), 140)

    def test_interaction_coverage(self):
        # Independent hand checks of the non-local decisions in each oracle.
        interactions = {
            'cache_misses': ([[[0, 4], [1, -4], [3, 1]], 2], [2, 1]),
            'stock_batches': ([[[[0, 1]], [[0, 2], [1, -3]], [[1, -1], [1, -1]]]], [[3, 0], [1]]),
            'led_strip': ([[[1, 'xy'], [-4, 'abcd']], 3], 'dbc'),
            'highlight': ([[[1, 3], [2, 3], [1, -6]] + [[0, 1]] * 4, 4], [3, 7]),
            'migration_order': ([[[1, 0], [2, 2]], 4], [1, 0, 3]),
            'offer_fills': ([[[2, 2], [1, 1], [1, 3], [3, -2]]], [0, 1, 1]),
        }
        for c in CASES:
            with self.subTest(case=c.id):
                covered = c.checks + [(helper_inputs(c, a), answer[1 if 'newest_first' in c.caller else 0])
                                      for a, answer in c.caller_checks]
                self.assertTrue(interactions[c.id] in covered)

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Requires restricted macOS grader')
    def test_references_and_false_positives(self):
        for c in CASES:
            with self.subTest(case=c.id):
                solution = c.signature + '\n' + REFERENCES[c.id]
                result = check(c, dict(finish='stop', answer=f'```python\n{solution}\n```'))
                self.assertEqual(result['delivery'], 'fenced')
                self.assertTrue(result['solved'], result)
                self.assertEqual(result['unit'], {'pass': len(c.checks)})
                self.assertEqual(result['caller'], {'pass': len(c.caller_checks)})
                broken = check(c, dict(finish='stop', answer=c.broken))
                self.assertEqual(broken['delivery'], 'plain')
                self.assertTrue(broken['example'])
                self.assertFalse(broken['solved'])
                for scope in ('unit', 'caller'):
                    self.assertEqual(set(broken[scope]), {'pass', 'wrong'}, broken)
