"""Hand-written responses only."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from quality.adaptive47.pilot import BANK, jobs, outcomes
from quality.adaptive47.prepare import decisions, problems, solvers
from quality.adaptive47.route import choice, prompt
from quality.adaptive47.solve import run
from quality.adaptive47.strategies import generate, ARMS
from quality.public32.prepare import RULES


class Routing(unittest.TestCase):
    def test_strict(self):
        for value in ('DIRECT','PLAN'):
            self.assertEqual(choice(' '+value+'\n','stop'),(value,True))
        for value in ('plan','DIRECT plus','PLAN\nDIRECT','','"PLAN"'):
            self.assertEqual(choice(value,'stop'),('PLAN',False))
        self.assertEqual(choice('DIRECT','length'),('PLAN',False))

    def test_reversed_menu(self):
        original = prompt('T','risk')
        reverse = prompt('T','risk',True)
        self.assertNotEqual(original,reverse)
        self.assertCountEqual(original.splitlines(),reverse.splitlines())

    def test_direct(self):
        calls, log = [], []
        def request(*args):
            calls.append(args)
            return 'DIRECT' if len(calls)==1 else 'reply'
        task = 'def f(x): Return x'
        self.assertEqual(run(task,'risk',request,log.append),'reply')
        self.assertEqual(calls,[(prompt(RULES+task,'risk'),3072,256),(RULES+task,3072,1024)])
        self.assertEqual(log,['DIRECT'])

    def test_plan_and_custom_preserve_original(self):
        for mode, budgets in [('predict',[256,512,512]), ('custom',[256,1024])]:
            calls = []
            def request(*args):
                calls.append(args)
                return 'PLAN' if mode=='predict' and len(calls)==1 else 'note "untrusted"'
            task = 'def f(x): Return x'
            run(task,mode,request,lambda _:None)
            self.assertEqual([r[-1] for r in calls],budgets)
            self.assertTrue(all(r[0].startswith(RULES+task) for r in calls))
            self.assertIn(json.dumps('note "untrusted"'),calls[-1][0])

    def test_history(self):
        self.assertEqual(len(jobs(BANK)),32)
        self.assertEqual(len(outcomes()),32)

    def test_staging(self):
        with TemporaryDirectory() as temp:
            work = Path(temp)/'solver'
            solvers(work)
            for row in (work/'inputs.sha256').read_text().splitlines():
                sha, file = row.split()
                self.assertEqual(sha,hashlib.sha256((work/file).read_bytes()).hexdigest())
            self.assertFalse(list(work.rglob('cases*')))
            subprocess.run([sys.executable,'-B','-c','import client, workflow; assert client.payload("add",False)["qwen4_mode"]=="coding"'],cwd=work,check=True)
            self.assertEqual(json.loads((work/'jobs.json').read_text()),problems())
        for item in decisions('risk'):
            self.assertEqual({q[0] for q in item['requests']},{'pick','reverse'})

    def test_schedule(self):
        for group in range(4):
            first = []
            for block in range(4):
                calls = []
                def send(*args):
                    calls.append(args)
                    return 'ok','stop'
                generate(group+4*block, 'task', '', send, None)
                first.append(calls[0][0])
                self.assertEqual(len(calls),6)
                self.assertCountEqual([a for a,s,_,_ in calls if s=='answer'],ARMS)
                for arm in ARMS:
                    expect = 1024 if arm in ('PLAN','DIRECT') else 1280
                    self.assertEqual(sum(b for a,_,_,b in calls if a==arm), expect)
            self.assertCountEqual(first,ARMS)
