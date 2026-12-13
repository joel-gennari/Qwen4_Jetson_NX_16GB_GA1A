import unittest
from collections import Counter
from chat import clarification
from quality.decomp45 import workflow as w
from quality.decomp45.prepare import inputs
from quality.decomp45.report import summary


class Workflow(unittest.TestCase):
    def trace(self, check='Task: run\nPlan: go\nAsk: NONE', plan='Use positions', reason='stop'):
        log = {}
        def send(arm, stage, text):
            log[arm,stage] = text
            if stage == 'check':
                return check, 'stop'
            if stage == 'plan':
                return plan, reason
            return '', 'stop'
        w.generate(0,'task','Use positions',send,clarification)
        return log

    def test_balanced(self):
        for column in zip(*(w.order(i) for i in range(len(inputs())))):
            self.assertEqual(Counter(column),dict.fromkeys('ABCD',3))

    def test_equal_information(self):
        log = self.trace()
        self.assertEqual(log['A','answer'],log['B','answer'])
        self.assertEqual(log['C','answer'],log['D','answer'])
        self.assertEqual(log['B','check'],clarification.planning(
            [dict(role='user',content='task')])['messages'][0]['content'])
        self.assertNotIn('Use positions',log['C','plan'])

    def test_plans(self):
        self.assertNotIn(('B','answer'), self.trace(check='junk'))
        for plan,reason in [('abc','length'),(' ','stop'),('x'*1401,'stop')]:
            self.assertNotIn(('C','answer'),self.trace(plan=plan,reason=reason))
        log = self.trace(check='Task: run\nPlan: extra\nAsk: Why?')
        self.assertNotIn('extra',log['B','answer'])
        self.assertIn('User clarification',log['B','answer'])

    def test_duplicates(self):
        with self.assertRaises(ValueError):
            summary({'rows':[dict(id='one',arm='A')]*2})
