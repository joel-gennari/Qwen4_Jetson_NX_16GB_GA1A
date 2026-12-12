"""Check the frozen fixtures against independent, handwritten one-line solutions."""
import json
import unittest

from quality.grade import grade
from quality.norm23.cases import DEV, TEST

# References use only the operations available to candidates in the restricted worker.
EXPRESSIONS = {
    'odd_pallet': 'next(x for x in range(n,n+2*size) if x % (2*size) == size)',
    'suffix_code': 'str(int(text[max((i+1 for i,c in enumerate(text) if not c.isdigit()),default=0):])) if text[-1:].isdigit() else ""',
    'end_blanks': 'sum(not any(xs[:i+1]) or not any(xs[i:]) for i in range(len(xs)))',
    'revisited': 'sum(sum(steps[:i]) in [sum(steps[:j]) for j in range(i)] for i in range(1,len(steps)+1))',
    'nearest_offer': 'min(((abs(x-goal),-i,x) for i,x in enumerate(xs) if x>=0),default=(0,0,-1))[2]',
    'deficit_start': 'next((i for i in range(len(xs)-width+1) if sum(xs[i:i+width])<0),-1)',
    'leaf_token': '"".join(text.split(".")[-1].split(" ")).lower()',
    'closing_gain': 'max(sum(xs[i:]) for i in range(len(xs)+1))',
    'diagonal_tax': 'sum(abs(x) for x,y in rows if x*y<0 and abs(x)==abs(y))',
    'common_bundles': 'sum(min(xs.count(v),ys.count(v)) for v in set(xs))',
    'folded_index': 'width-1-abs(n%(2*width-2)-(width-1))',
    'late_hours': 'sum(h%24 < 6 or h%24 >= 22 for h in range(start,stop+24*(stop<start)))',
    'free_item_bill': '(n - n//(pack+1))*price',
    'echo_vowels': '"".join(c for c in "aeiou" if word.lower().count(c)>1)',
    'separated_pairs': 'sum(xs[i+2:].count(target-x) for i,x in enumerate(xs))',
    'positive_bursts': 'sum(x>0 and y<=0 for x,y in zip(xs,[0]+xs))',
    'canonical_tags': '"|".join(sorted({s.strip().lower() for s in text.split(",") if s.strip()}))',
    'round_table': 'max(0,min(abs(a-b),total-abs(a-b))-1)',
    'widest_band': 'max((hi-lo+1 for lo,hi in rows if lo<=hi),default=0)',
    'reservoir_loss': 'max(0,sum(xs)-cap)',
    'negated_terms': 'sum(min(int(token),0) for token in text.split() if token!="-")',
    'record_lows': 'sum(x < min(xs[:i]) for i,x in enumerate(xs) if i)',
    'lattice_rows': 'sum(n!=0 and n%step==0 for n in range(lo,hi+1))',
    'second_mark': 'min((i for i,m in rows if m == sorted({v for _,v in rows})[-2]),default=-1) if len({v for _,v in rows})>1 else -1',
}


class FrozenTasks(unittest.TestCase):
    def test_separate_banks_and_inputs(self):
        self.assertEqual((len(DEV),len(TEST)),(12,12))
        self.assertEqual(len(EXPRESSIONS),24)
        self.assertEqual({t[0] for t in DEV+TEST},set(EXPRESSIONS))
        self.assertEqual(len({t[2] for t in DEV+TEST}),24)
        for name,params,spec,_,public,hidden in DEV+TEST:
            with self.subTest(name=name):
                self.assertNotIn('\n',spec)
                self.assertEqual((len(public),len(hidden)),(2,10))
                self.assertEqual(len({json.dumps(args) for args,_ in public+hidden}),12)
                for args,want in public+hidden:
                    self.assertEqual(len(args),len(params.split(', ')))
                    self.assertIn(type(want),(int,str))

    def test_references_and_mutants(self):
        for name,params,_,broken,public,hidden in DEV+TEST:
            with self.subTest(name=name):
                prefix = f'def {name}({params}):\n    return '
                self.assertEqual(grade(name,prefix+EXPRESSIONS[name],public+hidden),['pass']*12)
                errors = grade(name,prefix+broken,public+hidden)
                self.assertEqual(errors[:2],['wrong','wrong'])
                self.assertIn('wrong',errors[2:])
                self.assertLessEqual(set(errors),{'pass','wrong'})
