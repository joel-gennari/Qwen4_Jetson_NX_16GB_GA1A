"""Exercise the staged transport and scoring replay using only handwritten replies."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import unittest
from unittest.mock import patch

from quality.decomp45.prepare import build, inputs
from quality.decomp45.report import collect, summary
from quality.decomp45.tasks import TASKS


class Replay(unittest.TestCase):
    def test_mock_round(self):
        with TemporaryDirectory() as folder:
            base = Path(folder)
            work = base / 'round'
            tasks = TASKS[:2]
            build(work, [dict(id=k, problem=v, external='A plan') for k,v in inputs(tasks).items()])
            (base/'solutions.private').write_text(json.dumps(dict.fromkeys(inputs(tasks),'mock')))
            fixture = """
from pathlib import Path
import client
from transport import digest
def call(body):
    text = body['messages'][0]['content']
    if body['max_tokens'] == 768:
        answer='Task: test\\nPlan: test\\nAsk: NONE'
    else:
        answer='fixture'
    return answer,dict(finish='stop', thought=True, prompt_sha256=digest(text),
        answer_sha256=digest(answer), wall_s=1.0, predicted_n=40, predicted_ms=1000,
        cache_n=0)
client.call=call
client.idle=lambda:None
client.run(Path('.'))
"""
            result = subprocess.run([sys.executable,'-B','-c',fixture],cwd=work,
                                    text=True,capture_output=True,check=True)
            (work/'rows.jsonl').write_text(result.stdout)
            (work/'exit').write_text('0')
            (work/'guard.csv').write_text('max_C,available_MiB\n45,1900\n')
            with patch('quality.decomp45.report.grade',return_value=['pass']):
                totals = summary(collect(work, tasks, lambda k: [([],0)]))
                self.assertEqual([totals[x]['qwen_requests'] for x in 'ABCDE'], [2,4,4,2,0])
                self.assertTrue(all(row['solved']==2 for row in totals.values()))
                (work/'answers.private').write_text('"modified"\n')
                with self.assertRaises(ValueError):
                    collect(work, tasks, lambda k: [([],0)])
