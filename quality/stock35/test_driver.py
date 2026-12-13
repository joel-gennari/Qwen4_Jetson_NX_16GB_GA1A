"""Exercise every path offline using a disposable fake transport."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from quality.stock35.tasks import TASKS
from quality.stock35.cases import VALUES, cases


class Design(unittest.TestCase):
    def test_domains(self):
        self.assertEqual(len(TASKS), 12)
        for i, (name, _, rule) in enumerate(TASKS):
            self.assertEqual(bool(rule), i%4 == 1)
            self.assertEqual(name in VALUES, i%4 >= 2)
            if name not in VALUES:
                trials = list(cases(name))
                self.assertEqual(len({json.dumps(x[0]) for x in trials}), len(trials))
        self.assertIn(([[1, 0, 1]], [2]), list(cases('islands')))
        self.assertIn(([[1, 1]], 1), list(cases('pivot')))
        self.assertIn(([[1, 3, 1]], [3, 1]), list(cases('queue')))

    def test_driver(self):
        with patch.object(sys, 'path', ['chat', *sys.path, 'quality/stock35']):
            from quality.stock35 import client

        def response(path, data=None):
            if path == 'slots':
                return io.BytesIO(b'[{"n_ctx":32768,"is_processing":false}]')
            if engine == 'boost':
                with log.open('a') as stream:
                    stream.write('qwen4_route=coding\n')
            text = 'Task: goal\nPlan: plan\nAsk: Which? | Assume: Test.' if data['max_tokens']==768 else '[]'
            metrics = dict(predicted_ms=10, predicted_n=1, prompt_n=1, cache_n=0, prompt_ms=10)
            event = dict(timings=metrics, choices=[dict(delta=dict(content=text, reasoning='private'), finish_reason='stop')])
            return io.BytesIO(b'data: '+json.dumps(event).encode()+b'\n')

        with tempfile.TemporaryDirectory() as temp, patch.object(client,'request',response), patch.object(client,'sleep'):
            root = Path(temp)
            log = root/'log'
            log.touch()
            for engine in ('boost', 'stock'):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    client.run(root, engine, 0, log)
                rows = [json.loads(line) for line in out.getvalue().splitlines()]
                self.assertEqual(len(rows), 21 if engine == 'boost' else 5)
                self.assertNotIn('private', (root/f'{engine}0.private').read_text())
