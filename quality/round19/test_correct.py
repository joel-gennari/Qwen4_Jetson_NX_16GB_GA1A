import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from quality.round19 import thinking


class CorrectionHelper(unittest.TestCase):
    def test_helper(self):
        from quality.round19.correct import request
        job = dict(name='add',parameters=['x'],spec='add one',implementation='def add(x): return x',
                   examples=[([1],2), ([2],3)],outcomes=['wrong','wrong'])
        original, short = request(job,False), request(job,True)
        self.assertEqual(original['messages'],short['messages'])
        self.assertEqual(short['reasoning_budget_tokens'],512)
        self.assertEqual(original['max_tokens'],384)
        with self.assertRaises(ValueError):
            request(dict(job,outcomes=['pass','pass']),True)

    def test_documented_job(self):
        from quality.round19.correct import request
        from quality.round19.prepare import FENCE
        example = Path(__file__).with_name('README.md').read_text().split(FENCE+'json\n')[2].split(FENCE)[0]
        body = request(json.loads(example), True)
        self.assertEqual(body['reasoning_budget_tokens'],512)
        self.assertIn('cartons(7, 3) expected 3 (wrong)',body['messages'][0]['content'])

    @patch.object(thinking,'read',return_value=[{'is_processing':False}])
    def test_reject_missing_signal(self,_):
        with TemporaryDirectory() as tmp:
            log = Path(tmp)/'log'
            log.touch()
            def stream(*_):
                with log.open('a') as f:
                    print('qwen4_route=edits',file=f)
                return io.BytesIO(('data: '+json.dumps(dict(
                    choices=[dict(delta=dict(content='code'),finish_reason='stop')],
                    timings=dict(cache_n=0,predicted_ms=1,predicted_n=3,prompt_n=100)))+'\n').encode())
            with patch.object(thinking,'request',stream):
                with self.assertRaises(RuntimeError):
                    thinking.collect(thinking.short('test'),log)
