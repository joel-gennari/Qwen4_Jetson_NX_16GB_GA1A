import unittest

from jetson.prefix87 import trial


class TestTrial(unittest.TestCase):
    def test_one_pinned_change(self):
        for text in ('',trial.ANCHOR*2):
            with self.assertRaises(ValueError):
                trial.patch(text)
        text = trial.patch('begin '+trial.ANCHOR+' end')
        self.assertIn('>= 128',text)
        self.assertIn('<= 2048 ? 24 : 4',text)
        self.assertTrue(text.startswith('begin ') and text.endswith(' end'))

    def test_cases(self):
        cases = list(trial.cases())
        self.assertEqual(len(cases),15)
        for i in range(0,12,4):
            fresh, edit, append, repeat = cases[i:i+4]
            self.assertNotEqual(fresh[3], edit[3])
            self.assertTrue(append[2].startswith(edit[2]))
            self.assertEqual(append[2:],repeat[2:])
        for _, _, prompt, result in cases[12:]:
            self.assertEqual(prompt.count('1'),int(result))

    def test_aggregate_rejects_missing_or_different_output(self):
        from jetson.prefix87.report import compare
        rows = [dict(arm=arm,index=i,size=size,kind=kind,ok=True,stop='stop',
                     digest='matched',wall_ms=1,fresh=42,cached=0,generated=2)
                for i,arm in enumerate('ABBAAB') for size,kind,_,_ in trial.cases()]
        self.assertEqual(len(list(compare(rows))),15)
        with self.assertRaises(ValueError):
            list(compare(rows[1:]))
        rows[-1]['digest'] = 'different'
        with self.assertRaises(ValueError):
            list(compare(rows))
