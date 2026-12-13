import unittest
from chat import clarification as c
from quality.clarify31.cases import BANK, cases
from quality.clarify31.issues import ISSUES, inputs


class Design(unittest.TestCase):
    def test_tasks(self):
        self.assertEqual(BANK.keys(), ISSUES.keys())
        self.assertEqual(sum(bool(d) for q,d in ISSUES.values()), 6)
        for name,fn in BANK.items():
            direct, caller = cases(fn)
            self.assertEqual((len(direct),len(caller)), (42,40))
            self.assertTrue(all(type(n) is int for _,n in direct+caller))
            q,data,detail = inputs(name)
            original = c.original(q,data)
            plan = c.planning([dict(role='user',content=original)])
            self.assertTrue(plan['messages'][0]['content'].startswith(original))
            self.assertTrue(c.confirmed(original,detail).startswith(original))
            if detail:
                self.assertNotIn(detail,plan['messages'][0]['content'])

    def test_boundaries(self):
        n=2**53+3
        examples=[([1,4],2,2),([-2,-1,0,1,2],2,2),([1,1,1,2,2],2,1),
                  ([-1,6],3,4),([6,5,5],1,2),([1,3,1],2,2),([3,0,-4,4,-1],2,7),
                  ([n,n+1],2,1),([0,2,2,-1],2,1),([3,-4,8,4],2,0),([],3,0),([0,2,-2],2,2)]
        for name,(xs,k,want) in zip(ISSUES,examples,strict=True):
            self.assertEqual(BANK[name](xs,k),want,name)
