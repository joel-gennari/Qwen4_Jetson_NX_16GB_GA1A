import unittest

from quality.distill64.prepare import jobs
from quality.distill64.workflow import blocked, fingerprint, run


class TestWorkflow(unittest.TestCase):
    def test_separation(self):
        job, = jobs('smoke')
        self.assertEqual(set(job), {'id', 'turns', 'ideal', 'fixed', 'order', 'solvers'})
        seen = {}

        def send(stage, body):
            seen[stage] = body
            return '  keep signed only  ', 'stop'

        run(job, send)
        self.assertEqual(list(seen), ['direct', 'interpret', 'distilled', 'both', 'ideal'])
        for key, body in seen.items():
            self.assertFalse(body['cache_prompt'])
            self.assertTrue(body['chat_template_kwargs']['enable_thinking'])
            text = body['messages'][-1]['content']
            self.assertTrue(text.endswith(job['fixed']))
            self.assertEqual(text.count(job['fixed']), 1)
            if key in ('direct','interpret','both'):
                self.assertIn(job['turns'][0], [m['content'] for m in body['messages']])
        self.assertEqual(seen['distilled']['messages'], [
            dict(role='user', content='keep signed only\n\nFixed material:\n' + job['fixed'])])
        self.assertIn('keep signed only', seen['both']['messages'][-1]['content'])
        self.assertEqual(seen['direct']['reasoning_budget_tokens'],
                         sum(seen[k]['reasoning_budget_tokens'] for k in ('interpret','distilled')))
        self.assertNotEqual(fingerprint(seen['direct']), fingerprint(seen['both']))

    def test_refuse_bad_handoffs(self):
        for note, stop in [('ASK: Which?', 'stop'), ('ASK Which?', 'stop'),
                           ('partial', 'length'), ('\t', 'stop'), ('<|im_end|>', 'stop')]:
            self.assertTrue(blocked(note, stop))
            seen = []

            def send(stage, body):
                seen.append(stage)
                return note, stop

            run(next(jobs('smoke')), send)
            self.assertEqual(seen, ['direct','interpret','ideal'])

    def test_stress_workflow(self):
        from quality.distill64 import compact, screen
        from chat.specialists import FORMAT_REMINDER
        for job in screen.jobs():
            self.assertEqual(set(job), {'id','turns','fixed','order','reminder'})
            seen = {}

            def fake(stage, body):
                seen[stage] = body
                return 'Do the task', 'stop'

            compact.run(job, fake)
            self.assertEqual(len(seen), 5)
            self.assertEqual(seen['distilled'], seen['compact'])
            self.assertEqual(seen['interpret']['messages'][1:], seen['shorten']['messages'][1:])
            for stage in ('direct','compact','distilled'):
                self.assertEqual(seen[stage]['messages'][0]['content'], FORMAT_REMINDER)
            self.assertEqual(len(seen['compact']['messages']), 2)
            self.assertTrue(seen['compact']['messages'][-1]['content'].endswith(job['fixed']))
