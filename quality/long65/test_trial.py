import json
import unittest

from quality.long65 import trial, workflow
from chat.specialists import FORMAT_REMINDER


class TestTrial(unittest.TestCase):
    def test_boundaries(self):
        job, = trial.jobs('smoke')
        self.assertNotIn('expected', job)
        seen = {}

        def send(stage, body):
            seen[stage] = body
            return 'The final request', 'stop'

        workflow.run(job,send)
        self.assertEqual(seen['distilled']['messages'], [
            dict(role='system', content=FORMAT_REMINDER),
            dict(role='user', content='The final request\n\nFixed material:\n'+job['fixed'])])
        for stage in trial.ARMS:
            body = seen[stage]
            self.assertEqual(body['messages'][0]['content'], FORMAT_REMINDER)
            self.assertFalse(body['cache_prompt'])
            self.assertEqual(body['reasoning_budget_tokens'], 1536)
        self.assertIn(job['turns'][0],str(seen['both']))
        self.assertIn('The final request',str(seen['both']))
        self.assertNotIn('The final request',str(seen['direct']))
        self.assertEqual(seen['interpret']['reasoning_budget_tokens'],1024)

    def test_blocked(self):
        for note, finish in [('ASK What time?', 'stop'), ('unfinished', 'length')]:
            seen = []

            def send(stage, body):
                seen.append(stage)
                return note, finish

            workflow.run(next(trial.jobs('smoke')),send)
            self.assertEqual(seen,['direct','interpret'])

    def test_isolation(self):
        from quality.long65 import isolated
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as root:
            folder = Path(root)/'batch'
            isolated.stage(folder,'long')
            self.assertEqual(json.loads((folder/'jobs.json').read_text()), list(trial.jobs('long')))
            self.assertIn('127.0.0.1:18094/', (folder/'transport.py').read_text())
            self.assertIn("with_name('server.log')", (folder/'short.py').read_text())
            self.assertNotIn('logs/latest', (folder/'short.py').read_text())
            self.assertEqual((folder/'worker.py').read_bytes(),Path('jetson/switch55/worker.py').read_bytes())
