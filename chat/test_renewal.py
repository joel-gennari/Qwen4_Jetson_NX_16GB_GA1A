"""Synthetic, client-side renewal. No model or filesystem access."""
from dataclasses import replace
from unittest.mock import Mock
import unittest

from renewal import Read, Task, bridge_counter, plan


TASK = Task('Keep the spelling “colour”.\nDo not edit.', (' Lead with Ω  ', 'Keep & signs.'),
            'Parser checked.', 'Awaiting validation.', 'Report the value.')
A = Read('settings.txt', 'flag="a&b"\n')
B = Read('other.txt', 'Other value')


def count(n, window=32768):
    return dict(input_tokens=n, context_window=window, max_output_tokens=3072,
                fits=n+3072 <= window)


def run(*counts, task=TASK, reads=(A, B), **options):
    values = {r.path: r.content for r in reads}
    counter = Mock(side_effect=counts)
    result = plan(task, reads, reload=values.__getitem__, measure=counter,
                  pending=False, **options)
    assert result.body in [call.args[0] for call in counter.call_args_list]
    return result


class Renewal(unittest.TestCase):
    def test_validate_local_connection_before_counting(self):
        for key in (None, '', 'fixture\ninvalid', 'fixture key', 'fixtureΩ'):
            with self.assertRaisesRegex(ValueError, 'GA1A_KEY') as err:
                bridge_counter(key)
            self.assertNotIn('fixture', str(err.exception))
        for port in (False, -1, 0, 65536):
            with self.assertRaisesRegex(ValueError, 'port'):
                bridge_counter('fixture', port)

    def test_boundaries_and_verbatim_handoff(self):
        for n, action in ((19199, 'continue'), (19200, 'compact'),
                          (23999, 'compact'), (24000, 'prepare'),
                          (27199, 'prepare'), (27200, 'renew')):
            with self.subTest(n=n):
                p = run(count(n, 32000), count(1200, 32000), model='qwen4-off')
                self.assertEqual(p.action, action)
                self.assertEqual(p.body['model'], 'qwen4-off')
                self.assertEqual(p.budget['input_tokens'], 1200 if action == 'renew' else n)
                if action in ('prepare', 'renew'):
                    for value in (TASK.goal, *TASK.rules, TASK.verified, TASK.blockers,
                                  TASK.next_step, A.path, A.content, B.path, B.content):
                        self.assertIn(value, p.handoff)
                    self.assertEqual(len(p.body['messages']) == 1, action == 'renew')
                else:
                    self.assertIsNone(p.handoff)

    def test_explicit_fresh_and_changing_profile(self):
        p = run(count(600), fresh=True)
        self.assertEqual(p.action, 'renew')
        self.assertEqual(p.body['messages'], [dict(role='user', content=p.handoff)])
        with self.assertRaisesRegex(ValueError, 'boolean'):
            run(fresh='yes')
        for after in (count(800, 49152), dict(count(800), max_output_tokens=1024)):
            with self.assertRaisesRegex(ValueError, 'reservation changed'):
                run(count(30000), after)

    def test_exact_fit_and_early_overflow(self):
        # A 3072-token reservation takes more than 40% of this small slot.
        self.assertEqual(run(count(3928, 7000)).action, 'continue')
        p = run(count(3929, 7000), count(3928, 7000))
        self.assertEqual(p.action, 'renew')
        self.assertEqual(p.budget['input_tokens'], 3928)
        with self.assertRaisesRegex(ValueError, 'cannot fit'):
            run(count(3929, 7000), count(3929, 7000))

    def test_compact_only_whole_pairs(self):
        twin = Read('different.txt', A.content)
        history = [A, twin, A]
        low = run(count(5000), reads=history)
        high = run(count(20000), count(9000), reads=history)
        self.assertEqual(low.reads, (A, twin, A))
        self.assertEqual(high.reads, (A, twin))
        self.assertEqual(history, [A, twin, A])
        self.assertEqual(high.budget['input_tokens'], 9000)
        for p in (low, high):
            for message, read in zip(p.body['messages'][1:-1], p.reads, strict=True):
                self.assertIn(read.path, message['content'])
                self.assertTrue(message['content'].endswith(read.content))

    def test_only_explicit_focus_can_drop_an_unrelated_file(self):
        task = replace(TASK, sources=(A.path,))
        p = run(count(26000), count(1300), task=task)
        self.assertEqual(p.reads, (A, B))
        self.assertNotIn(B.content, p.handoff)
        p = run(count(30000), count(1300), task=task)
        self.assertEqual(p.reads, (A,))
        self.assertEqual(p.body['messages'][0]['content'], p.handoff)
        for sources in ((), (A.path, A.path), ('unknown',)):
            with self.assertRaises(ValueError):
                run(task=replace(TASK, sources=sources))

    def test_stale_always_replaced_and_never_sent_for_counting(self):
        counter = Mock(return_value=count(1000))
        p = plan(TASK, [A, A], reload=lambda path: 'latest', measure=counter, pending=False)
        self.assertEqual(p.reads, (Read(A.path, 'latest'),))
        sent = str(counter.call_args)
        self.assertNotIn(A.content.strip(), sent)
        self.assertIn('Superseded reads', sent)
        self.assertIn('latest', sent)

    def test_decisions_missing_evidence_and_incomplete_reads(self):
        reload, measure = Mock(), Mock()
        for pending in (True, None, 0, 'false'):
            with self.assertRaises(ValueError):
                plan(TASK, [A], reload=reload, measure=measure, pending=pending)
        reload.assert_not_called()
        for reads in ([], [None], [Read('abc', '')], [Read('a\nb', 'x')]):
            with self.assertRaises(ValueError):
                plan(TASK, reads, reload=reload, measure=measure, pending=False)
        for value in (None, '', FileNotFoundError('private')):
            with self.assertRaisesRegex(ValueError, 'required current read'):
                plan(TASK, [A], reload=Mock(side_effect=[value]), measure=measure, pending=False)
        measure.assert_not_called()

    def test_concurrent_edit_and_bad_counts_invalidate_plan(self):
        with self.assertRaisesRegex(ValueError, 'changed'):
            plan(TASK, [A], reload=Mock(side_effect=['old','new']),
                 measure=lambda body: count(1000), pending=False)
        for counts in ({}, None, count(-10), count(True), dict(count(30000), fits=True)):
            with self.assertRaisesRegex(ValueError, 'counts'):
                run(counts)

    def test_body_too_large_skips_to_fresh_count_or_refuses(self):
        big = Read(B.path, 'Ω'*180000)
        p = run(count(1000), task=replace(TASK, sources=(A.path,)), reads=[A, big])
        self.assertEqual(p.action, 'renew')
        with self.assertRaisesRegex(ValueError, 'cannot fit'):
            run(reads=[big])
