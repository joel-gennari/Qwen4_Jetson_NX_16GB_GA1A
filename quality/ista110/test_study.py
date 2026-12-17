from contextlib import redirect_stdout
from io import BytesIO,StringIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quality.ista110 import plan,bundle,report
from jetson.ista96.repairs import CASES


class Study(unittest.TestCase):
    def test_prompts(self):
        jobs=plan.schedule(CASES[:6],plan.ARMS)
        self.assertEqual(len(jobs),42)
        for c in CASES[:6]:
            tasks={j['arm']:j for j in jobs if j['name']==c.id}
            self.assertEqual(tasks['direct']['prompt'],c.prompt)
            for style in ('repair','guided'):
                prompt=tasks[style+'0']['prompt']
                self.assertTrue(prompt.startswith(c.prompt+'\n\n'))
                for n in (0,256,512):
                    j=tasks[style+str(n)]
                    self.assertEqual((j['budget'],j['prompt']),(n,prompt))

    def test_bundle(self):
        for stage in ('dev','confirm'):
            with TemporaryDirectory() as temp, patch.object(bundle,'verified',return_value=(CASES[:2],plan.ARMS)):
                out=Path(temp)/'out'
                bundle.build(out,stage)
                script=(out/'run').read_text()
                subprocess.run(['bash','-n',out/'run'],check=True)
                self.assertEqual(script.count('\nowner_idle\n'),2)
                self.assertIn('start 9>&-',script)
                self.assertEqual(script.index('arm 0 ')<script.index('arm 1 '),stage=='dev')
                for line in (out/'inputs.sha256').read_text().splitlines():
                    from hashlib import sha256
                    digest,name=line.split()
                    self.assertEqual(digest,sha256((out/name).read_bytes()).hexdigest())
                self.assertEqual(len(json.loads((out/'tasks.json').read_text())),14)
                self.assertFalse((out/'repairs.py').exists())
                self.assertFalse((out/'report.py').exists())

    def test_accounting(self):
        with TemporaryDirectory() as d:
            log=Path(d)/'0.log'
            log.touch()
            def fake(url,body):
                if url:
                    return BytesIO(b'{"input_tokens":300}')
                log.write_text('qwen4_route=coding')
                event=dict(choices=[dict(delta=dict(content='visible',reasoning_content='private signal'),
                                         finish_reason='stop')],timings=dict(prompt_n=300,cache_n=0,predicted_n=61))
                return BytesIO(('data: '+json.dumps(event)+'\n\ndata: [DONE]\n').encode())
            # Execute only this repository's own generated client module.
            ns={}
            exec(bundle.client_source(),ns)
            ns['post']=fake
            job=plan.schedule(CASES[:1],['repair256'])[0]
            output=StringIO()
            with redirect_stdout(output):
                ns['measure'](job,log)
            row=json.loads(output.getvalue())
            self.assertEqual(row['answer_sha256'],plan.digest('visible'))
            self.assertNotIn('visible',output.getvalue())
            self.assertNotIn('private signal',output.getvalue())
            self.assertEqual(json.loads(log.with_suffix('.private').read_text()),[job['name'],job['arm'],'visible'])
            self.assertTrue(row['thought'])

    def test_select(self):
        m=dict(solves=2,delivery_failures=0,request_s=10,grading_s=1,signal_errors=[])
        self.assertEqual(report.select(dict(a=m,b=dict(m,solves=3,request_s=12))),'b')
        self.assertEqual(report.select(dict(a=m,b=dict(m,solves=3,signal_errors=['s']))),'a')
        self.assertEqual(report.select(dict(a=m,b=dict(m,request_s=9,delivery_failures=1))),'a')
        self.assertEqual(report.select(dict(a=m,b=dict(m,request_s=9))),'b')

    def test_grade_tamper(self):
        c=CASES[0]
        r=dict(name=c.id,arm='guided0',answer_sha256='a'*64,finish='stop')
        g=dict(r,delivery='plain',solved=True,grading_seconds=0.1,example=True,
               unit={'pass':len(c.checks)},caller={'pass':len(c.caller_checks)})
        report.validate(r,g,c)
        for change in (dict(example=False),dict(caller={'pass':1}),dict(answer_sha256='b'*64)):
            with self.assertRaises(ValueError):
                report.validate(r,dict(g,**change),c)

    def test_independent_winners(self):
        from quality.ista110.lock import selection
        locked, arms = selection(dict(gaia=dict(selected='repair0'),ista=dict(selected='guided256')))
        self.assertEqual(locked,dict(gaia='repair0',ista='guided256'))
        self.assertEqual(arms,('repair0','guided256','guided512','guided0'))
        same = dict(selected='guided512')
        self.assertEqual(selection(dict(gaia=same,ista=same))[1],('guided512','guided0'))

    def test_public_check_only(self):
        from quality.ista110.retry import choose
        row=dict(name='fixture',arm='direct',answer_sha256='a'*64)
        public=dict(row,verdict='pass',seconds=.04)
        self.assertEqual(choose(dict(row,solved=False),public),'direct')
        for reason in ('delivery','example'):
            self.assertEqual(choose(row,dict(public,verdict=reason)),'guided512')
        with self.assertRaises(ValueError):
            choose(row,dict(public,answer_sha256='b'*64))
