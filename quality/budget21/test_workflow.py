import unittest
from quality.budget21.run import payload, BUDGETS
from quality.budget21.workflow import corrections, schedule, targets, verify_retries, TASKS


class TestWorkflow(unittest.TestCase):
    def setUp(self):
        self.ok = dict(checks=['pass','pass','wrong'])
        self.bad = dict(checks=['wrong','pass','secret'])
        self.row = dict(name=TASKS[0][0],results=[self.ok,self.bad,self.bad])

    def test_only_visible_failures(self):
        self.assertEqual(targets(self.row),[1])
        self.assertEqual(targets(dict(results=[self.ok]*3)),[])
        self.assertEqual(targets(dict(results=[self.ok,self.ok,self.bad])),[0,1])
        prompt, = corrections([self.row],{self.row['name']:['unused','attempt']})
        self.assertIn('attempt', prompt['text'])
        for word in ('unused','secret'):
            self.assertNotIn(word,prompt['text'])

    def test_constant_limits_and_matched_order(self):
        bodies = [payload('request',n) for n in BUDGETS]
        for n, body in zip(BUDGETS,bodies):
            self.assertEqual(body.pop('reasoning_budget_tokens',0),n)
            self.assertEqual(body.pop('chat_template_kwargs'),{'enable_thinking':bool(n)})
            self.assertEqual(body['max_tokens'],1536)
            self.assertFalse(body['cache_prompt'])
        self.assertEqual(bodies,[bodies[0]]*3)
        items = list(schedule([dict(part=i) for i in range(3)]))
        self.assertEqual([j['budget'] for j in items],[0,256,512,256,512,0,512,0,256])

    def test_unmatched_retries(self):
        records = [dict(name=self.row['name'],part=1,arm='rewrite',budget=b,limit=1536,
                        route='edits',cached=0,observed=bool(b),tokens=12,wall_s=1,
                        generation_ms=700,finish='stop',prompt_sha256='a') for b in BUDGETS]
        verify_retries([self.row],records)
        for change in [dict(prompt_sha256='b'),dict(cached=2),dict(observed=False),dict(part=0)]:
            with self.assertRaises(ValueError):
                verify_retries([self.row],records[:2]+[dict(records[-1],**change)])

class TestReview(unittest.TestCase):
    def test_stop_and_verify(self):
        from quality.budget21.review import decide
        job = dict(name='add',parameters=['x'],spec='Add one.',implementation='def add(x): return x',
                   examples=[([1],2),([3],4)],outcomes=['wrong','wrong'],corrections=0,
                   hidden='held-out secret')
        for b in BUDGETS:
            response = decide(job,b)
            self.assertEqual(response['action'],'review')
            self.assertEqual(response['request'].get('reasoning_budget_tokens',0),b)
            self.assertNotIn(job['hidden'],str(response))
        self.assertEqual(decide(dict(job,corrections=1),256)['action'],'stop')
        self.assertEqual(decide(dict(job,outcomes=['pass']*2),512)['action'],'verify')
        for invalid in (dict(outcomes=['pass']),dict(corrections=False),dict(outcomes=['pass','unknown'])):
            with self.assertRaises(ValueError):
                decide(dict(job,**invalid),256)
