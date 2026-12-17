import json
from pathlib import Path
import unittest

from quality.grade import grade
from quality.ista110.repairs import HOLDOUT
from quality.ista110.test_repairs import REFERENCES, helper_inputs
from quality.ista112.repairs import CASES
from quality.ista112.test_repairs import REFERENCES as HARD
from quality.ista113.probes import PROBES, caller_probes
from quality.ista113.workspace import Project


class Branches(unittest.TestCase):
    def test_discard_and_bounds(self):
        base = Project.original(HOLDOUT[0], b'x' * 1000)
        for full in (True, False):
            a, b, c = base.fork([b'a', b'b', b'c'], copy_all=full)
            self.assertEqual((a.helper, b.helper, c.helper), (b'a', b'b', b'c'))
            self.assertEqual(a.caller, base.caller)
            self.assertEqual(a.unchanged is b.unchanged, not full)
            with self.assertRaises(AttributeError):
                b.helper = b'overwrite'
            del a, b, c
            self.assertEqual(base, Project.original(HOLDOUT[0], b'x' * 1000))
        for edits in ([], [b'x']*4, [bytearray(10)], [b'x'*16385]):
            with self.assertRaises(ValueError):
                base.fork(edits)

    def test_disjoint(self):
        disjoint(self, HOLDOUT + CASES, PROBES)

    @unittest.skipUnless(Path('/usr/bin/sandbox-exec').is_file(), 'Restricted Mac grader')
    def test_references(self):
        references(self, HOLDOUT + CASES, PROBES, REFERENCES | HARD)


def disjoint(test, cases, probes):
    test.assertEqual(set(probes), {c.id for c in cases})
    for case in cases:
        with test.subTest(case=case.id):
            reserved = {json.dumps(a) for a, _ in case.checks}
            reserved.update(json.dumps(helper_inputs(case, a))
                            for a, _ in [case.example] + case.caller_checks)
            seen = {json.dumps(helper_inputs(case, a)) for a, _ in caller_probes(case, probes)}
            test.assertEqual(len(seen), 2)
            test.assertTrue(seen.isdisjoint(reserved))


def references(test, cases, probes, solutions):
    for case in cases:
        with test.subTest(case=case.id):
            checks = list(caller_probes(case, probes))
            src = case.signature + '\n' + solutions[case.id]
            test.assertEqual(grade('run', case.wrap(src), checks, islower_check=True), ['pass']*2)
            test.assertIn('wrong', grade('run', case.wrap(case.broken), checks, islower_check=True))


class Selection(unittest.TestCase):
    def test_hidden_failure_never_unlocks_another_attempt(self):
        from quality.ista113.replay import score, select
        gates = {a: dict(example=True, probes=True, seconds=0.1) for a in 'ABC'}
        rows = {a: dict(seconds=1) for a in gates}
        grades = {a: dict(solved=a != 'A', grading_seconds=0.3) for a in gates}
        self.assertEqual(select(gates, 'three'), ('A', 'A'))
        self.assertEqual(select(gates, 'eager'), ('A', 'ABC'))
        tasks = [('t', gates, rows, grades)]
        result = score(tasks, 'three')
        self.assertEqual(result['failed_final'], ['t'])
        self.assertEqual(result['seconds'], 1.4)
        self.assertEqual(score(tasks, 'eager')['seconds'], 3.6)
        gates['A']['probes'] = False
        self.assertEqual(select(gates, 'example'), ('A', 'A'))
        self.assertEqual(select(gates, 'three'), ('B', 'AB'))
        self.assertEqual(select(gates, 'two'), ('C', 'AC'))
        gates['B']['probes'] = gates['C']['probes'] = False
        result = score(tasks, 'three')
        self.assertEqual(result['abstained'], ['t'])
        self.assertEqual(result['seconds'], 3.3)
        self.assertEqual(result['verified_per_hour'], 0)

    def test_evidence_and_mismatched_digest(self):
        from quality.ista113.replay import ROOT, evaluate
        path = ROOT / 'lab-113'
        data = json.loads((path/'screens.json').read_text())
        result = evaluate(data)
        self.assertEqual(result, json.loads((path/'summary.json').read_text()))
        for model in result.values():
            self.assertEqual(model['three']['selected'], model['eager']['selected'])
            self.assertEqual(sum(model['eager']['calls'].values()), 42)
        data['gates']['ista']['lock_depth']['A']['answer_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'Detached'):
            evaluate(data)
