import unittest
from quality.refine56 import budget, tasks


class Budget(unittest.TestCase):
    def test_only_solver_cap_changes(self):
        def evaluate(repeat):
            observed = []
            def call(messages, limit, calls):
                observed.append((messages,limit))
                calls.append(dict(finish='stop'))
                return 'fixed' if limit == 128 else '[4,5]'
            if repeat:
                rows = budget.repeat(call)
            else:
                class Mock:
                    def turn(self,*args):
                        return {}, []
                lab = Mock()
                lab.call = call
                rows = tasks.evaluate(lab)['repairs']
            return observed, [(r['arm'],r['name'],r['grade']) for r in rows]
        original, baseline = evaluate(False)
        longer, actual = evaluate(True)
        self.assertEqual(actual, baseline)
        self.assertEqual(len(longer),45)
        self.assertEqual(27,sum(limit==384 for _,limit in longer))
        self.assertEqual(longer,[(m,384 if n==64 else n) for m,n in original])
