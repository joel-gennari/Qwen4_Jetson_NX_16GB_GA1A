import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quality.adaptive47 import collect, report
from quality.adaptive47.general import GENERAL, expected
from quality.adaptive47.prepare import decisions, problems
from quality.adaptive47.questions import export
from quality.adaptive47.strategies import generate, ARMS
from quality.adaptive47.tasks import TASKS
from quality.decomp45.prepare import digest


class Measurement(unittest.TestCase):
    def test_blind_pack(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)/'new'
            export(root)
            self.assertEqual(len(list(root.iterdir())),30)
            for job in problems():
                self.assertEqual((root/(job['id']+'.txt')).read_text(),job['problem'])
            with self.assertRaises(FileExistsError):
                export(root)

    def test_numeric(self):
        task = GENERAL[0]
        right = str(expected(task['id']))
        for text, status in [(right,'pass'),('0'+right,'format'),(right+'.','format'),
                             ('Answer '+right,'format'),('1','behavior')]:
            item = dict(answer=text,finish='stop')
            self.assertEqual(collect.assess(task,item)['status'],status)
        self.assertEqual(collect.assess(task,dict(answer=right,finish='length'))['status'],'cutoff')

    def test_integer_no_python_contract(self):
        for job in decisions('risk')[16:]:
            for _,text,budget in job['requests']:
                self.assertNotIn('produce the function.',text)
                self.assertEqual(budget,256)
        for i,job in enumerate(problems()[16:]):
            calls = []
            def send(*args):
                calls.append(args)
                return 'test','stop'
            generate(i,job['problem'],'integer',send,None)
            self.assertEqual(len(calls),6)
            for arm, stage, text, budget in calls:
                self.assertTrue(text.startswith(job['problem']))
                if stage=='answer':
                    self.assertNotIn('requested Python function',text)

    def test_retry_conditions(self):
        first = {(t['id'],a):dict(answer='reviewed',finish='stop') for a in ARMS for t in TASKS}
        with patch('quality.adaptive47.collect.grade',return_value=['pass']*5):
            screen = collect.screen(first)
        self.assertEqual(collect.retry_jobs(first,screen),[])
        key = TASKS[0]['id']
        screen[key]['CUSTOM']['checks']=['wrong']*5
        job, = collect.retry_jobs(first,screen)
        (name,text,budget), = job['requests']
        self.assertEqual((name,budget),('CUSTOM',1024))
        self.assertIn(json.dumps(collect.examples(key)[:2]),text)
        first[key,'CUSTOM']['answer']='substitution'
        with self.assertRaises(ValueError):
            collect.retry_jobs(first,screen)

    def test_review_filter(self):
        first = {(t['id'],a):dict(answer='unsafe',finish='stop') for a in ARMS for t in TASKS}
        with patch.object(collect,'WITHHELD',{digest('unsafe')}), patch.object(collect,'grade') as grader:
            self.assertFalse(collect.retry_jobs(first,collect.screen(first)))
            row = collect.assess(TASKS[0],next(iter(first.values())))
            self.assertEqual(row['status'],'restricted')
            grader.assert_not_called()

    def test_routed_cost_and_no_hindsight(self):
        call = dict(wall_s=2,predicted_n=10,predicted_ms=1000,finish='stop')
        decision = dict(call=call,pick='DIRECT',valid=True)
        source = dict(status='behavior',grade_s=1,calls=[call],screen=dict(grade_s=2),
                      retry=dict(status='pass',grade_s=4,call=call))
        records = {('a','DIRECT'):source}
        choices = {'a':{'pick':decision}}
        first = report.attempt(records,choices,'a','pick',False)
        final = report.attempt(records,choices,'a','pick',True)
        self.assertEqual((first['status'],len(first['calls']),first['grading']),('behavior',2,1))
        self.assertEqual((final['status'],len(final['calls']),final['grading']),('pass',3,6))

    def test_failure_blocks_only_affected_plan(self):
        answers = []
        def send(arm,stage,*args):
            if stage=='answer':
                answers.append(arm)
            return 'unused', 'stop' if stage=='answer' else 'length'
        generate(0,'task','',send,None)
        self.assertCountEqual(answers,['DIRECT','LONG'])
