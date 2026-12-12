import unittest
from quality.direct25 import cases as c


class Cases(unittest.TestCase):
    def test_coverage(self):
        jobs = list(c.fresh())
        self.assertEqual(len(c.BANK),30)
        self.assertEqual(len(jobs),36)
        for name, data in jobs:
            fn = c.BANK[name]
            direct, callers = c.cases(fn)
            self.assertEqual((len(direct),len(callers)),(42,40))
            self.assertEqual(len({(tuple(xs),k) for (xs,k),_ in direct+callers}),82)
            for i, ((xs,k), want) in enumerate(direct[:2]):
                wrong = len(xs) - int(c.stub(fn).endswith('- 1'))
                self.assertEqual(want == wrong, bool(i))
                self.assertIn(f'expected {want}, got {wrong}', data['messages'][0]['content'])
            self.assertIn(c.caller_expr(name),data['messages'][0]['content'])
            self.assertTrue(all(type(want) is int for _,want in direct+callers))
            self.assertNotIn('qwen4_depth',data)
            self.assertFalse(data['cache_prompt'])
        for name, data in jobs[30:]:
            self.assertEqual(data['messages'],dict(jobs[:30])[name]['messages'])
            self.assertEqual(data['reasoning_budget_tokens'],512)

    def test_edges(self):
        self.assertEqual(c.unique_frames([1,1,1],3),0)
        self.assertEqual(c.unique_frames([1,1,2],3),1)
        self.assertEqual(c.frame([-4,-1,-2],2),-3)
        self.assertEqual(c.plateau([1,1,1,3,4,4],2),2)
        self.assertEqual(c.reserve([-4,2,-7],2),11)
        self.assertEqual(c.recall([0,0,0,1,0],2),3)
        self.assertEqual(c.tie_break([2,6,9,2],4),3)
        self.assertEqual(c.drift([1,0,1],1),4)
        self.assertEqual(c.cooldown([7,2,7,3,4,7],4),2)
        self.assertEqual(c.fleet([4,-2,3],3),3)
        self.assertEqual(c.basins([4,1,3],2),1)


class Format(unittest.TestCase):
    def test_contract(self):
        from quality.direct25.grade import replacement
        self.assertIsNotNone(replacement('jumps','return sum(x >= k for x in xs)'))
        for candidate in (
            'return', 'return 5\nx=1', 'return (x:=k)', 'return xs.pop()', 'return (lambda: 5)()',
            'return 0; xs.clear()', 'def jumps(xs,k): return 0','```python\nreturn 0\n```'
        ):
            self.assertIsNone(replacement('jumps',candidate),candidate)

    def test_worker_round_trip(self):
        from quality.direct25.grade import new_grade
        check = new_grade('jumps','return sum(y-x >= k for x,y in zip(xs,xs[1:]))',False)
        self.assertEqual(check,dict(status='pass',checks=['pass']*82))
        self.assertEqual(new_grade('jumps','return 0',False)['status'],'wrong')
        self.assertEqual(new_grade('jumps','return 0',True)['status'],'cutoff')
