"""Offline checks for the isolated router trial and its content-free evidence."""
import unittest
from jetson.reuse91 import report, verified


class VerificationTests(unittest.TestCase):
    def test_reject_unknown_source(self):
        with self.assertRaises(ValueError):
            verified.patch('unknown revision', prefix_only=True)

    def test_collect(self):
        log = 'qwen4_route=coding task=1\n' * 3
        count = 'ga1a_verified offered=24 kept=21\n'
        row, = report.collect([{}], log + count * 2)
        self.assertEqual(row, dict(route='coding', offered=48, kept=42))
        for bad in (log + log, log + 'ga1a_verified offered=4 kept=5', log[:log.index('\n')+1]*2 + count + log.splitlines()[0]):
            with self.assertRaises(ValueError):
                report.collect([{}], bad)

    def test_matched_arms(self):
        for name, kept in [('verified', 253), ('prefix', 186)]:
            rows = report.read(name)
            counts = report.summary(rows)
            self.assertEqual(counts['B']['kept'], kept)
            self.assertEqual(counts['A']['ok'], 6)
            for a,b in zip(rows[::2], rows[1::2]):
                self.assertEqual(a['digest'], b['digest'])
                self.assertEqual(a['ok'], b['ok'])
                self.assertEqual(a['tokens'], b['tokens'])

    def test_fail_closed(self):
        for change in (dict(source_hash='bad'), dict(cancelled=False), dict(arm='B'),
                       dict(offered=1), dict(kept=99), dict(stop='length')):
            rows = report.read('prefix')
            rows[0].update(change)
            with self.assertRaises(ValueError):
                report.summary(rows)
