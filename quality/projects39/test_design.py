import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from quality.projects39.keys import TASKS, expected
from quality.projects39.prepare import prepare
from quality.projects39.tasks import SPECS


class Projects(unittest.TestCase):
    def test_oracles(self):
        self.assertEqual(len({k for k, *_ in TASKS}),20)
        self.assertEqual(sum(bool(d) for _,_,d in TASKS),10)
        for i,(_,text,_) in enumerate(TASKS):
            self.assertEqual(text.count('--- '),16)
            patch=expected(i)
            self.assertEqual(len(patch),2)
            for path,old,new in zip(patch,SPECS[i][4:6],patch.values(),strict=True):
                self.assertIn('--- '+path+'\n', text)
                self.assertNotEqual(old,new)

    def test_offline_driver(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'dry'
            prepare(path)
            self.assertFalse((path/'keys.py').exists())
            subprocess.run([sys.executable,'-B','-c',"""
import client,io,json,contextlib
from pathlib import Path
def fake(body,log,cancel=None):
    stage=body['max_tokens']
    answer='Task: Goal\\nPlan: patch\\nAsk: NONE' if stage==768 else '{}'
    return answer,dict(thought=True,routes=['coding'] if engine=='boost' else [],draft_n=0,finish='stop')
client.generate=fake
client.request=lambda path:io.BytesIO(b'[{"is_processing":false,"n_ctx":32768}]')
for engine in ['boost','stock']:
    for i,count in enumerate([7,7,6]):
        output=io.StringIO()
        with contextlib.redirect_stdout(output):
            client.run(Path('.'),engine,i,None)
        assert len(output.getvalue().splitlines())==count*(5 if engine=='boost' else 1)
"""],cwd=path,check=True)

    def test_scores(self):
        from quality.projects39.report import score
        first,second = expected(0)
        patch = expected(0)
        self.assertEqual(score(0,json.dumps(patch),'stop'),'pass')
        for value,grade in [('{}','files'),('bad','format'),('{"x":1,"x":1}','format'),
                            (json.dumps({first:True,second:12}),'format'),
                            (json.dumps({first:5,second:1}),'values')]:
            self.assertEqual(score(0,value,'stop'),grade)
            self.assertEqual(score(0,value,'length'),'cutoff')

    def test_file_discovery_only(self):
        sys.path.insert(0,str(Path('chat').resolve()))
        try:
            import shared_work
        finally:
            sys.path.pop(0)
        for i,(_,prompt,_) in enumerate(TASKS):
            trace = shared_work.dependencies(prompt)
            self.assertEqual(len(trace),4)
            self.assertEqual(set(trace[2:]),set(expected(i)))

    def test_report_integrity(self):
        from quality.projects39.report import OUT, summary, validate
        data=json.loads((OUT/'run.json').read_text())
        self.assertEqual(summary(data),json.loads((OUT/'summary.json').read_text()))
        with self.assertRaises(ValueError):
            validate(dict(rows=data['rows'][:-1]))
        with self.assertRaises(ValueError):
            validate(dict(rows=data['rows']+data['rows'][-1:]))
        data['rows'][0]['prompt_sha256']=''
        with self.assertRaises(ValueError):
            validate(data)
