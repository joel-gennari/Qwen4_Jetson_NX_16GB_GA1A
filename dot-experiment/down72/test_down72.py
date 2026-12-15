import unittest
from build import fixture
from score import MODES, TYPES, score, select, reduction


class Projection72(unittest.TestCase):
    def test_schedule(self):
        src=fixture()
        self.assertIn('72149 : 72101',src)
        self.assertIn('modes=14;',src)
        self.assertEqual(src.count('down71<type,'),13)
        self.assertEqual(MODES[6],(8,1,0,2))
        for w,_,_,tiles in MODES:
            rows=[2*(b*w*tiles+t+w*j)+s for b in range(1024//w//tiles)
                  for t in range(w) for j in range(tiles) for s in range(2)]
            self.assertEqual(sorted(rows),list(range(2048)))

    def test_gates(self):
        lines=[]
        for seed in (0,1):
            for kind in TYPES:
                for u in (0,8,24,40):
                    lines.append(f'parity {kind} {seed} {u} 1064960')
                    if u>=24:
                        lines.extend(f'timing {kind} {seed} {u} {i} 100 77 76 99 99 99 99 80 98 98 98 98 98 98'
                                     for i in range(24))
        raw='\n'.join(lines+['complete'])
        data=score(raw)
        self.assertAlmostEqual(reduction(data,0),.24)
        self.assertEqual(select(data,'xs'),2)
        for k in TYPES:
            row=list(data[1,k,40])
            row[2]=81 if k!='xxs' else 101
            data[1,k,40]=row
            self.assertEqual(select(data,k),0 if k=='xxs' else 7)
        for old in ('1064960','timing xs','complete','100 77'):
            with self.assertRaises(ValueError):
                score(raw.replace(old,'',1))
