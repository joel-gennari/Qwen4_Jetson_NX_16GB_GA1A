import unittest
from quality.round19 import prepare as p, evaluate as e, run


class Method(unittest.TestCase):
    def test_public_only(self):
        a = dict(checks=['pass', 'pass', 'wrong'])
        self.assertTrue(p.public(a))
        self.assertFalse(p.public(dict(checks=[])))
        task = p.bank('logic')[0]
        self.assertEqual(p.fresh(*task[:3], task[4]).count('assert '), 2)
        self.assertEqual(run.body('a','examples')['stop'], ['\n'])
        self.assertNotIn('stop', run.body('a','rewrite'))

    def test_pipeline(self):
        fns = [('one','x'), ('two','y')]
        src = e.definitions('def one(x): return x+2\ndef two(y): return y*3', fns)
        task = ('toy','issue',*fns, ('x','two(one(x))',[([1],9)],[([0],6)]))
        self.assertEqual(e.pipeline(task, src)['status'], 'pass')
        self.assertEqual(e.pipeline(task, [None, src[1]])['status'], 'incomplete')
        self.assertEqual(e.definitions('def wrong(x): return x', fns), [None,None])
        self.assertEqual(e.definitions('def one(y): return y', fns[:1]), [None])

    def test_single_target(self):
        from unittest.mock import patch
        a = ('one','x','add one','x', [([1],2), ([0],1)], [([2],3)])
        b = ('two','y','double','y', [([1],2), ([0],0)], [([2],4)])
        project = ('toy','wrong count',a,b,('x','two(one(x))',[],[]))
        ok = dict(checks=['pass','pass','wrong'])
        bad = dict(checks=['pass','wrong','wrong'])
        with patch.object(p, 'bank', return_value=[project]):
            first = list(p.initial('projects'))
            self.assertEqual(len(first), 1)
            jobs = list(p.followup('projects', [dict(results=[ok,bad,bad])]))
            self.assertEqual([j['arm'] for j in jobs], ['repeat','rewrite'])
            self.assertEqual(jobs[0]['text'], first[0]['text'])
            self.assertEqual(jobs[1]['part'], 1)
            self.assertNotIn('one(',jobs[1]['text'])
            self.assertFalse(list(p.followup('projects', [dict(results=[ok,ok,ok])])))
            self.assertEqual(len(list(p.followup('projects', [dict(results=[ok,ok,bad])]))),3)

    def test_two_fences(self):
        from quality.round19.layout import normalize
        block = p.FENCE + 'python\ndef f(x): return x\n' + p.FENCE
        self.assertEqual(normalize(block), block)
        self.assertEqual(normalize(block+'\n'+block).count('def f'), 2)
        self.assertNotIn(p.FENCE, normalize(block+'\n'+block))
        prose = block+'\nexplanation\n'+block
        self.assertEqual(normalize(prose), prose)

    def test_helper(self):
        from quality.round19.assist import request
        for label in p.BANKS:
            for task in p.bank(label):
                functions = task[2:4] if label.startswith('projects') else [task]
                for name, params, spec, broken, examples, _ in functions:
                    job = dict(name=name, parameters=params.split(', '), spec=spec,
                               broken=broken, examples=examples)
                    self.assertEqual(request(job), run.body(p.fresh(name,params,spec,examples),'rewrite'))
                    self.assertEqual(request(job)['max_tokens'],384)

    def test_patch_helper(self):
        from quality.round19.patch import requests
        for label in ('projects','projects_check'):
            for task, job in zip(p.bank(label),p.initial(label)):
                name, issue, a, b, caller = task
                modules = [dict(name=f[0], parameters=f[1].split(', '), spec=f[2], broken=f[3], examples=f[4])
                           for f in (a,b)]
                data = dict(name=name,issue=issue,modules=modules,
                            caller=dict(parameters=caller[0].split(', '),expression=caller[1]))
                self.assertEqual(requests(data,None),[run.body(job['text'],'patch')])
                focused = [run.body(p.fresh(*f[:3],f[4]),'rewrite') for f in (a,b)]
                self.assertEqual(requests(data,['@caller']),focused)
                self.assertEqual(requests(data,[b[0]]),focused[1:])

    def test_example_job(self):
        import json
        from pathlib import Path
        from quality.round19.patch import requests
        fence = p.FENCE
        text = Path(__file__).with_name('README.md').read_text()
        job = json.loads(text.split(fence + 'json\n',1)[1].split(fence,1)[0])
        self.assertEqual(len(requests(job,None)),1)
        self.assertEqual(len(requests(job,['invoice'])),1)
        self.assertEqual(len(requests(job,['@caller'])),2)
        with self.assertRaises(ValueError):
            requests(job,['unknown'])

    def test_feedback(self):
        from quality.round19.feedback_trial import prompt
        text = prompt('bill','x','double','def bill(x): return x',
                      [([1],2),([0],0)], ['wrong','pass'])
        self.assertIn('bill(1) expected 2 (wrong)',text)
        self.assertIn('bill(0) expected 0 (pass)',text)
        self.assertIn('def bill(x): return x',text)
