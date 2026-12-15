"""Optional diagnostics on hand-written candidates. No generated code execution."""
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

from ga1a_worker import engine, jobs, lint, recovery
from ga1a_worker.test_engine import Model


RUFF = os.environ.get('GA1A_TEST_RUFF')
BAD = 'def fare(distance): return distnace + 3  # noqa: F821'
GOOD = 'def fare(distance): return distance + 3'


class Diagnostics(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.project = root/'work'
        self.project.mkdir()
        self.queue = jobs.Queue(root/'queue')
        self.path = self.project/'fare.py'
        self.path.write_text('def fare(distance): return distance\n')
        self.caller = self.project/'ride.py'
        self.caller.write_text('from fare import fare\ncharge = fare(8)\n')
        self.original = self.path.read_text()
        self.step = dict(id='fix', target='fare.py', reads=['ride.py'], needs=[],
                         work='Add a fixed surcharge.', ruff_names=True,
                         checks=[dict(id='syntax', path='fare.py', python_syntax=True)])
        self.plan = dict(goal='Apply a surcharge.', rules=[], steps=[self.step],
                         integration=[dict(id='caller', path='ride.py', exact=self.caller.read_text())])

    def submit(self, automatic=False):
        self.key = self.queue.submit(self.project, self.plan, allow_read=True, allow_edits=automatic)['id']

    def run_once(self, model, binary=None):
        engine.serve(self.queue, model, once=True, ruff=binary)
        return engine.control(self.queue, self.key, 'status')

    def test_configuration(self):
        for value in ('/path/to/tool', False, 1, None):
            self.step['ruff_names'] = value
            with self.assertRaises(ValueError):
                jobs.validate(self.plan)
        self.step.update(ruff_names=True, target='fare.txt')
        with self.assertRaises(ValueError):
            jobs.validate(self.plan)

    def test_operator_only(self):
        with patch.object(lint, '_command') as run:
            link = self.project.parent/'link'
            link.symlink_to(self.path)
            for path in ('ruff', self.path, self.project/'not-installed', link):
                with self.assertRaises(lint.Unavailable):
                    lint.baseline(path, self.project, self.queue.root, '')
            run.assert_not_called()

    def test_version_and_replacement(self):
        path = self.project.parent/'binary'
        path.write_bytes(b'')
        with patch.object(lint, '_command', return_value=(0, b'ruff 0.14.9\n')):
            with self.assertRaises(lint.Unavailable):
                lint.baseline(path, self.project, self.queue.root, self.original)
        with patch.object(lint, '_command', side_effect=[(0, b'ruff 0.14.10\n'), (0, b'[]')]):
            ref = lint.baseline(path, self.project, self.queue.root, self.original)
            replacement = path.with_suffix('.new')
            replacement.write_bytes(b'')
            replacement.replace(path)
            with self.assertRaises(lint.Unavailable):
                lint.review(ref, GOOD)

    def test_pre_satisfied_no_candidate(self):
        self.step['checks'].append(dict(id='current', path='fare.py', exact=self.original))
        self.submit()
        result = self.run_once(Model())
        self.assertEqual(result['satisfied'], ['fix'])
        self.assertEqual(result['status'], 'complete')

    def test_invalid_unicode_reply(self):
        self.submit(True)
        with patch.object(lint, 'baseline', return_value=('mock', {})):
            result = self.run_once(Model('\ud800'))
        self.assertEqual(result['failed'], {'fix': ['invalid_reply']})
        self.assertEqual(self.original, self.path.read_text())

    def test_missing_tool(self):
        self.submit(True)
        result = self.run_once(Model())
        self.assertEqual((result['status'], result['reason'], result['attempts']),
                         ('paused', 'ruff_unavailable', 0))

    def test_error_after_dispatch(self):
        self.submit(True)
        with patch.object(lint, 'baseline', return_value=('mock', {})), \
                patch.object(lint, 'review', side_effect=lint.Unavailable):
            result = self.run_once(Model(GOOD))
        self.assertEqual((result['status'], result['reason'], result['attempts']),
                         ('paused', 'ruff_unavailable', 1))
        self.assertFalse(result['failed'])
        self.assertEqual(self.path.read_text(), self.original)
        engine.control(self.queue, self.key, 'resume')
        with patch.object(lint, 'baseline', return_value=('mock', {})), \
                patch.object(lint, 'review', return_value=[]):
            self.assertEqual(self.run_once(Model(GOOD))['status'], 'complete')

    def test_invalid_results(self):
        for result in ((0, b'\xff'), (2, b'[]'), (1, b'[]'), (0, b'{}'), (0, b'bad'), (1, b'[{}]')):
            with patch.object(lint, '_command', return_value=result), self.assertRaises(lint.Unavailable):
                list(lint._findings(None, 'x'))

    def test_review_before_proposal(self):
        self.submit()
        failure = dict(rule='F821', symbol='distnace', line=1, column=28)
        model = Model(BAD, GOOD)
        with patch.object(lint, 'baseline', return_value=('mock', {})), \
                patch.object(lint, 'review', side_effect=[[failure], []]):
            with patch.object(recovery.Workspace, 'propose', side_effect=AssertionError):
                result = self.run_once(model)
            self.assertEqual(result['diagnostics']['fix'], [failure])
            self.assertIsNone(result['digest'])
            self.queue = jobs.Queue(self.queue.root)
            result = self.run_once(model)
            self.assertEqual(model.sent[1]['previous_candidate_diagnostics'], [failure])
            self.assertEqual(model.sent[1]['last_failed_checks'], ['F821'])
            self.assertEqual(result['status'], 'waiting_approval')
            self.assertEqual(self.original, self.path.read_text())
        engine.control(self.queue, self.key, 'approve', result['digest'])
        result = self.run_once(Model())
        self.assertEqual(result['status'], 'complete')
        self.assertNotIn('diagnostics', result)
        self.assertEqual(self.path.read_text(), GOOD+'\n')

    @unittest.skipUnless(RUFF, 'Provide GA1A_TEST_RUFF for integration tests')
    def test_real_diagnostics(self):
        old = 'factor = legacy\n'
        def review(text):
            return lint.review(lint.baseline(RUFF, self.project, self.queue.root, old), text)
        self.assertEqual(review('# shifted\n'+old+GOOD), [])
        self.assertEqual(review(old+old)[0]['line'], 2)
        self.assertEqual(review(old+BAD)[0]['symbol'], 'distnace')
        self.assertEqual(review('x=0\ndef f():\n    x += 1')[0]['rule'], 'F823')
        ref = lint.baseline(RUFF, self.project, self.queue.root, 'def broken(:')
        self.assertEqual(lint.review(ref, GOOD), [])
        self.assertEqual(lint.review(ref, BAD)[0]['rule'], 'F821')
        self.assertEqual(review('def broken(:'), [dict(rule='python_syntax')])
        self.assertEqual(len(review('a+b+c+d+e')), 3)
        self.assertEqual(review('from transit import cost\ncharge = cost(8)'), [])
        self.assertEqual(review('def fare(distance): return distance - 3'), [])
        dynamic = 'globals()["fee"] = 3\ndef fare(distance): return distance + fee'
        self.assertEqual(review(dynamic)[0]['symbol'], 'fee')

    @unittest.skipUnless(RUFF, 'Provide GA1A_TEST_RUFF for integration tests')
    def test_real_paired_candidates(self):
        # A syntax check alone lets this typo reach manual approval.
        del self.step['ruff_names']
        self.submit()
        self.assertEqual(self.run_once(Model(BAD), RUFF)['status'], 'waiting_approval')
        engine.control(self.queue, self.key, 'cancel')
        self.step['ruff_names'] = True
        self.submit()
        result = self.run_once(Model(BAD), RUFF)
        self.assertEqual(result['failed'], {'fix': ['F821']})
        self.assertIsNone(result['digest'])
        self.assertEqual(self.path.read_text(), self.original)

    @unittest.skipUnless(RUFF, 'Provide GA1A_TEST_RUFF for integration tests')
    def test_real_retry_and_rollback(self):
        self.step['checks'].append(dict(id='surcharge', path='fare.py', contains='+ 3'))
        self.submit(True)
        model = Model(BAD, GOOD.replace('+', '-'), GOOD)
        self.assertEqual(self.run_once(model, RUFF)['failed']['fix'], ['F821'])
        self.assertEqual(self.run_once(model, RUFF)['failed']['fix'], ['surcharge'])
        self.assertEqual(self.path.read_text(), self.original)
        self.assertEqual(self.run_once(model, RUFF)['status'], 'complete')
        self.assertEqual(self.path.read_text(), GOOD+'\n')
        self.assertEqual(self.caller.read_text(), 'from fare import fare\ncharge = fare(8)\n')

    @unittest.skipUnless(RUFF, 'Provide GA1A_TEST_RUFF for integration tests')
    def test_real_repeated_failure(self):
        self.submit(True)
        model = Model(BAD, BAD.replace('distnace', 'dist'))
        engine.serve(self.queue, model, drain=True, ruff=RUFF)
        result = engine.control(self.queue, self.key, 'status')
        self.assertEqual(result['stops'], {'fix': 'repeated_check'})
        self.assertEqual(result['attempts'], 2)
        self.assertEqual(self.path.read_text(), self.original)
