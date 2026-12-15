import unittest
from build import fixture
from score import MODES, TYPES, score, select


class Probe(unittest.TestCase):
    def test_loaded_bytes(self):
        # Adjacent blocks pack into 33, 37 and 41 words.
        for size in (66,74,82):
            data=bytes(range(size*2))
            for ib in (0,1):
                for q in range(8):
                    for offset in ((q,q+8) if size==82 else (2*q,2*q+1)):
                        i=4*(ib*(size//4)+offset)
                        word=data[i:i+8]
                        self.assertEqual(len(word),8)
                        pos=ib*size+2+4*offset
                        self.assertEqual(word[2+ib*2:6+ib*2],data[pos:pos+4])

    def test_assignment(self):
        for w,_,_,tiles in MODES:
            rows=[2*(b*w*tiles+t+w*j)+s for b in range(1024//w//tiles)
                  for t in range(w) for j in range(tiles) for s in range(2)]
            self.assertEqual(sorted(rows),list(range(2048)))
            self.assertEqual(sorted(i for t in range(w*32) for i in range(t,144,w*32)),list(range(144)))
        src=fixture()
        self.assertEqual(src.count('down71<type,'),len(MODES))
        self.assertEqual(src.count('launch(m,stride,sy)'),1)
        for s in ('t6_down<type>','t7_down_five<type,false>','reuse_down<type,4>'):
            self.assertEqual(src.count(s),1)

    def test_measurements(self):
        lines=[]
        for seed in (0,1):
            for k in TYPES:
                for u in (0,8,24,40):
                    lines.append(f'parity {k} {seed} {u} 655360')
                    if u>=24:
                        lines.extend(f'timing {k} {seed} {u} {r} 100 81 84 95 98 95 96 91 97' for r in range(24))
        text='\n'.join(lines+['complete'])
        result=score(text)
        self.assertEqual(select(result,'xs'),1)
        result[1,'xs',40]=(100,101,84,95,98,95,96,91,97)
        self.assertEqual(select(result,'xs'),0)
        self.assertEqual(select(result,'s'),1)
        for token in ('655360','timing xs','complete','100 81'):
            with self.assertRaises(ValueError):
                score(text.replace(token,'',1))
