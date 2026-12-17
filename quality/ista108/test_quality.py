from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from quality.ista108 import bundle,client,keys,report,tasks


class Quality(unittest.TestCase):
    def test_prompts(self):
        self.assertFalse(tasks.DEV.keys() & tasks.RESERVE.keys())
        for bank,answers in ((tasks.DEV,keys.keys()),(tasks.RESERVE,keys.reserved())):
            self.assertEqual(bank.keys(),answers.keys())
            jobs=tasks.schedule(bank)
            for case in bank:
                group={j['arm']:j for j in jobs if j['name']==case}
                self.assertEqual(set(group),set(tasks.CONDITIONS))
                self.assertEqual(group['guided']['prompt'],group['short']['prompt'])
                self.assertTrue(group['guided']['prompt'].startswith(group['direct']['prompt']+'\n\n'))
                for arm,job in group.items():
                    body=client.request(job)
                    self.assertEqual(body.get('reasoning_budget_tokens',0),512 if arm=='short' else 0)
                    self.assertFalse(body['cache_prompt'])
        self.assertEqual(list(keys.keys().values()),list('BDAC')+['24','36','60','5','10','14','56','19'])

    def test_bundle(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'lab'
            bundle.build(out)
            for p in out.glob('*.py'):
                compile(p.read_text(),p.name,'exec')
            subprocess.run(['bash','-n',out/'run'],check=True)
            run=(out/'run').read_text()
            self.assertEqual(run.count('\nowner_idle\n'),2)
            self.assertIn('start 9>&-',run)
            self.assertEqual(run.count('\narm '),2)
            self.assertFalse((out/'keys.py').exists())
            self.assertEqual(json.loads((out/'tasks.json').read_text()),tasks.schedule())
            for line in (out/'inputs.sha256').read_text().splitlines():
                digest,name=line.split()
                self.assertEqual(sha256((out/name).read_bytes()).hexdigest(),digest)

    def test_stream(self):
        parts = [b'data: {"choices":[{"delta":{"reasoning_content":"ignored"}}]}',
                 b'data: {"choices":[{"delta":{"content":" B "},"finish_reason":"stop"}],"timings":{"n":1}}',
                 b'data: [DONE]']
        self.assertEqual(client.parse(parts),('B',True,{'n':1},'stop'))
        with self.assertRaises(ValueError):
            client.parse(parts[:-1])

    def test_no_partial_credit(self):
        base = dict(kind='patch',seconds=1,generated=2,thought=False,budget=0,finish='stop',value='A')
        rows = [dict(base,name=k) for k in 'abcd']
        rows[1].update(value=None)
        rows[2].update(finish='length')
        rows[3].update(thought=True,value='C')
        result=report.score(rows,dict.fromkeys('abcd','A'))
        self.assertEqual(result['solved'],1)
        self.assertEqual(result['seconds'],4)
        for key,case in zip(('format_errors','cutoffs','incorrect','signal_mismatches'),'bcdd'):
            self.assertEqual(result[key],[case])

    def test_payload_and_privacy(self):
        import io
        import contextlib
        from unittest.mock import patch
        job=next(j for j in tasks.schedule() if j['arm']=='short')
        with tempfile.TemporaryDirectory() as d:
            log=Path(d)/'diagnostic'
            log.touch()
            def fake(url,body):
                if url:
                    return io.BytesIO(b'{"input_tokens":123}')
                log.write_text('qwen4_route=coding')
                event=dict(choices=[dict(delta=dict(content='extra prose',reasoning_content='ignored'),
                                         finish_reason='stop')],
                           timings=dict(prompt_n=123,cache_n=0,predicted_n=61))
                return io.BytesIO(('data: '+json.dumps(event)+'\n\ndata: [DONE]\n').encode())
            output=io.StringIO()
            with patch.object(client,'post',fake), contextlib.redirect_stdout(output):
                client.measure(job,log)
            row=json.loads(output.getvalue())
            report.check_job(job,row)
            self.assertIsNone(row['value'])
            self.assertNotIn('ignored',output.getvalue())
            self.assertNotIn('extra prose',output.getvalue())
            with self.assertRaises(ValueError):
                report.check_job(job,dict(row,cache=1))
