from pathlib import Path
import unittest
from quality.long65 import evaluate, evaluator, recheck_client, screen


class RecheckTests(unittest.TestCase):
    def test_prompt_parity(self):
        job = next(evaluate.jobs('proof', Path('.')))
        original = {}

        def send(stage, body):
            original[stage] = body
            return ('KEEP' if stage == 'evaluate' else 'Unchanged task'), 'stop'

        evaluator.run(job, send)
        job.update(draft='Unchanged task', reverse=False,
                   standard=screen.fingerprint(original['evaluate']),
                   solver=screen.fingerprint(original['distilled']))
        for review, solve in [('KEEP', False), ('REPLACE\nUnchanged task', False),
                              ('REPLACE\nNew task', True), ('ASK Name?', False), ('Wrong', False)]:
            requests = {}

            def record(name, body):
                requests[name] = body
                return review, 'stop'

            recheck_client.run(job, record)
            self.assertEqual('revised' in requests, solve)
            self.assertEqual(requests['source']['messages'][0]['content'], screen.SOURCE_FIRST)
            requests['source']['messages'][0]['content'] = evaluator.EVALUATOR
            self.assertEqual(requests['source'], original['evaluate'])
            if solve:
                self.assertEqual(requests['revised']['messages'][1]['content'],
                                 'New task\n\nFixed material:\n' + job['fixed'])
        with self.assertRaises(ValueError):
            recheck_client.run(dict(job, draft='Changed'), record)
