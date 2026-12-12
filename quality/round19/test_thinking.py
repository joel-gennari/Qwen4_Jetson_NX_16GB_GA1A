import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from quality.round19 import thinking


class ShortTests(unittest.TestCase):
    @patch.object(thinking,'read',return_value=[{'is_processing':False}])
    def test_signal(self,_):
        req = thinking.short('test')
        self.assertEqual(req['reasoning_budget_tokens'],512)
        self.assertTrue(req['chat_template_kwargs']['enable_thinking'])
        with TemporaryDirectory() as tmp:
            log = Path(tmp)/'log'
            log.touch()
            def stream(*_):
                with log.open('a') as f:
                    print('qwen4_route=edits',file=f)
                return io.BytesIO(('data: '+json.dumps(dict(choices=[dict(delta=dict(
                    reasoning_content='discard',content='code'), finish_reason='stop')],
                    timings=dict(cache_n=0,predicted_ms=1,predicted_n=3,prompt_n=100)))+'\n').encode())
            with patch.object(thinking,'request',stream):
                reply,result = thinking.collect(req,log)
                self.assertEqual(reply,'code')
                self.assertTrue(result['observed'])
                self.assertNotIn('discard',str(result))
