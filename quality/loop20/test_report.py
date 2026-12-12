"""Offline checks for the Jetson comparison and its pairing requirements."""
import unittest

from quality.loop20.report import ORDER, report
from quality.loop20.trial import digest, jobs


class TestReport(unittest.TestCase):
    def setUp(self):
        bank = list(jobs())
        self.rows = []
        for pair in ORDER:
            block, n = map(int, pair)
            for i in range(block*4, block*4+4):
                name, body = bank[i]
                failed = (n == 1 and i == 0) or (n == 2 and i == 1)
                result = dict(status='wrong' if failed else 'pass',
                              checks=['pass', 'pass', 'wrong' if failed else 'pass'])
                self.rows.append(dict(name=name, block=block, passes=n, tokens=12,
                                      wall_s=2, generation_ms=1000, grade_s=.25,
                                      prompt_sha256=digest(body['messages'][0]['content']),
                                      prompt_tokens=300, cached=0, finish='stop',
                                      peak_C=45, min_MiB=2300, results=[result]))

    def test_equal_totals_hide_regressions(self):
        a, b, c = report(self.rows).values()
        self.assertEqual((a['solves'], b['solves'], c['solves']), (11, 11, 12))
        self.assertEqual(b['gained'], a['false_passes'])
        self.assertEqual(b['lost'], b['false_passes'])
        self.assertEqual(c['lost'], [])
        self.assertEqual(c['total_s'], 27)
        self.assertEqual(c['tokens_s'], 12)

    def test_no_partial_or_unmatched_run(self):
        with self.assertRaises(ValueError):
            report(self.rows[:-1])
        for change in (dict(passes=2), dict(cached=1), dict(prompt_tokens=299),
                       dict(prompt_sha256='x'), dict(tokens=385)):
            with self.assertRaises(ValueError):
                report([dict(self.rows[0], **change)] + self.rows[1:])
