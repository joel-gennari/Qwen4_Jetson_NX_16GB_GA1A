import unittest
from pathlib import Path

from analyze import QUALITY, load, validate
from trial16 import ORDER, requests, signature


class Contracts(unittest.TestCase):
    def test_original_function(self):
        def check(src):
            return signature('quota', '```python\n' + src + '\n```')
        self.assertTrue(check('def allowed(events, limit, window): pass'))
        self.assertFalse(check('class C:\n def allowed(events, limit, window): pass'))
        self.assertFalse(check('def allowed(events, window, limit): pass'))
        self.assertFalse(check('def allowed(events, limit, window, *args): pass'))
        self.assertFalse(check('async def allowed(events, limit, window): pass'))

    def test_same_user_tasks(self):
        arms = {a:[] for a in 'AB'}
        for i,(a,_) in enumerate(ORDER):
            arms[a].extend(requests(i,False))
        self.assertEqual(arms['A'],arms['B'])
        names = [t[0] for t,_ in arms['A']]
        self.assertEqual(len(set(names)),25)
        self.assertEqual(len(set(names)-set(QUALITY)),18)

    def test_screen_and_isolation(self):
        screen = Path(__file__).resolve().parents[2]/'results/2026-12-12/lab-16/screen'
        rows = load(screen,True)[0]['B']
        self.assertTrue(rows['quota']['signature'])
        self.assertTrue(rows['check_calendar']['correct'])
        task, edit = next(requests(1,True))
        row = rows['check_calendar']
        for changed in (dict(depth=3),dict(route='edits'),dict(answer='unfiltered'),
                        dict(timings=dict(row['timings'],cache_n=1))):
            with self.assertRaises(ValueError):
                validate(dict(row,**changed),'B',task,edit)


class Screening(unittest.TestCase):
    def setUp(self):
        from analyze import ORIGINAL, NEWER
        self.rows = {}
        self.arms = {}
        self.grades = {}
        for a,tps in [('A',40),('B',45)]:
            self.rows[a] = {k:dict(timings=dict(predicted_n=tps,predicted_ms=1000),finish='stop',
                                   total_s=1.1)
                            for k in ORIGINAL+NEWER+tuple('check_'+n for n in NEWER)+tuple(QUALITY)}
            groups = {g:dict(tps=tps,wall_tps=tps-2) for g in ('original','newer','combined','short','edits')}
            self.arms[a] = dict(groups,edit_matches=3,signatures=3,json_pass=3,cutoffs=[],syntax_misses=[],
                                solved=QUALITY.copy(),min_MiB=2200)
            self.grades[a] = {k:dict(counts={'pass':1}) for k in QUALITY}

    def passes(self):
        from analyze import decision
        return decision(self.arms,self.rows,self.grades)['passed']

    def test_both_trios_required(self):
        self.assertTrue(self.passes())
        self.arms['B']['newer']['wall_tps'] = 37
        self.assertFalse(self.passes())

    def test_no_lost_solves(self):
        self.arms['B']['solved'].remove('net_changes')
        self.assertFalse(self.passes())

    def test_quota_required_even_if_t7_failed(self):
        for arm in self.arms.values():
            arm['solved'].remove('allowed')
        self.assertFalse(self.passes())

    def test_no_format_regression_even_on_unsolved_tasks(self):
        for arm in self.arms.values():
            arm['solved'].remove('json_stride')
        self.grades['A']['json_stride']['counts'] = {'wrong_json_value':1}
        self.grades['B']['json_stride']['counts'] = {'malformed_json':1}
        self.assertFalse(self.passes())

    def test_no_speed_credit_for_misses(self):
        for change in [dict(signatures=2),dict(json_pass=2),dict(cutoffs=['cart']),
                       dict(edit_matches=2),dict(min_MiB=1500)]:
            old = self.arms['B']
            self.arms['B'] = dict(old,**change)
            self.assertFalse(self.passes())
            self.arms['B'] = old


class Evidence(unittest.TestCase):
    def test_reproduce_both_decisions_without_model_text(self):
        import json
        from analyze import report, rounded
        base = Path(__file__).resolve().parents[2]/'results/2026-12-12/lab-16'
        for path, passes in [(base/'compare',False),(base/'confirmation/compare',True)]:
            with self.subTest(path=path):
                outcome = report(path)
                self.assertEqual(rounded(outcome),json.loads((path/'summary.json').read_text()))
                self.assertIs(outcome['comparison']['passed'],passes)
                self.assertTrue(outcome['comparison']['gates']['speed'])
                self.assertIs(outcome['comparison']['gates']['quality'],passes)
