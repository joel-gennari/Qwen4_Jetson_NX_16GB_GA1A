import copy
from pathlib import Path
import json
import unittest

from quality.probe22 import bank, report, routes


class NativeTests(unittest.TestCase):
    out = Path('results/2026-12-13/lab-22')

    def test_digit_targets(self):
        import ast
        # Only hand-written arithmetic expressions in bank.py. No model outputs.
        from quality.probe22.recurrent import DIGITS
        for expr,target in bank.TRAIN+bank.TEST+DIGITS:
            tree = ast.parse(expr,mode='eval')
            self.assertFalse(any(isinstance(t,ast.Name) and t.id.startswith('_') for t in ast.walk(tree)))
            self.assertEqual(eval(compile(tree,'<fixture>','eval')),target)

    def test_routes(self):
        def tensor(slot,j):
            return f'{slot} 1 '+' '.join(map(str,range(j,j+8)))
        lines = ['begin 1','step 0']+[tensor(base+i,n) for n,base in enumerate((12,40,48)) for i in range(8)]
        rows = [dict(prompt_tokens=1,tokens=1)]
        data = routes.measure(lines,12,rows)
        self.assertEqual(routes.stats(data['pairs']['prompt12'])['mean'],1)
        self.assertEqual(routes.stats(data['pairs']['prompt13'])['mean'],2)
        for bad in (lines[:-1],lines+[lines[-1]],lines[:-1]+[tensor(55,250)]):
            with self.assertRaises((ValueError,KeyError)):
                routes.measure(bad,12,rows)

    def test_scores(self):
        records = json.loads((self.out/'regions.json').read_text())
        self.assertEqual(report.summary(records),json.loads((self.out/'placement.json').read_text()))
        bad = copy.deepcopy(records)
        bad['12']['selected'] = [0,0]
        with self.assertRaises(ValueError):
            report.summary(bad)

    def test_trace_controls(self):
        data = json.loads((self.out/'routes.json').read_text())
        for key,r in data.items():
            width = 16 if key=='28' else 8
            if key!='28':
                self.assertGreater(r['control'][0],0)
                self.assertFalse(any(r['control'][1:]))
            for stage in ('prompt','decode'):
                expected = width*sum(x['prompt_tokens'] if stage=='prompt' else x['tokens']-1
                                     for x in r['rows'][-4:])
                for pair in ('12','23','13'):
                    self.assertEqual(sum(r['pairs'][stage+pair]),expected)
            for i in range(9):
                self.assertEqual(sum(hist[i] for hist in r['by_layer_12'].values()),
                                 sum(r['pairs'][s+'12'][i] for s in ('prompt','decode')))

    def test_experts(self):
        from quality.probe22 import expert_report, recurrent
        self.assertEqual(len(recurrent.TASKS),12)
        routes_data = json.loads((self.out/'routes.json').read_text())['28']['by_layer_12']
        top = sorted(routes_data,key=lambda i:routes.stats(routes_data[i])['replaced'],reverse=True)[:4]
        self.assertEqual(sorted(map(int,top)),list(expert_report.LAYERS))
        steps = json.loads((self.out/'steps.json').read_text())['arms']
        for arm in steps.values():
            self.assertEqual(arm['mean'],round(arm['replaced']/arm['positions'],4))
            self.assertLessEqual(arm['changed'],arm['positions'])
        data = json.loads((self.out/'experts.json').read_text())
        self.assertEqual(expert_report.summarize(data),json.loads((self.out/'recurrence.json').read_text()))
        data['fit'][0]['param'][0]='0,0,0,0'
        with self.assertRaises(ValueError):
            expert_report.summarize(data)
