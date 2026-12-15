import unittest

from build import fixture, spec
from score import score, selected


class Projection(unittest.TestCase):
    def test_fixture(self):
        src=fixture()
        self.assertNotIn('hc8192',src)
        for m in range(1,7):
            sym,size=spec(m)
            self.assertIn(f'{sym}<<<grid,threads,{size},stream>>>',src)
            self.assertEqual(src.count(sym),2)
            self.assertLessEqual(size,71680)

    def test_tiles(self):
        for rows in (4,16):
            chunks=[(r,t) for r in range(rows) for t in range(128)]
            chunks.extend((i//8,128+i%8) for i in range(rows*8))
            self.assertEqual(sorted(chunks),[(r,t) for r in range(rows) for t in range(136)])
            for pitch in (544,560):
                addresses=[t//34*16*pitch+r*pitch+16*(t%34) for r,t in chunks]
                self.assertEqual(len(set(addresses)),len(chunks))
                self.assertLessEqual(max(addresses)+16,4*16*pitch)
            self.assertEqual(list(range(rows)),[i&(rows-1) for i in range(rows)])
        for w in range(4):
            self.assertEqual([2*w+8*(j//2)+j%2 for j in range(8)],
                             [2*w+8*i+u for i in range(4) for u in (0,1)])

    def test_measurements(self):
        lines=[]
        for seed in (70103,70419):
            for cols in (4,5):
                lines.append(f'parity {seed} {cols} {2*16*cols*260*6}')
                lines.extend(f'timing {seed} {cols} {i} 50 44 40 46 46 46 46' for i in range(28))
        text='\n'.join(lines+['complete'])
        self.assertEqual(selected(score(text)),2)
        self.assertIsNone(selected(score(text.replace('50 44 40','50 46 46',28))))
        self.assertIsNone(selected(score(text[:text.index('parity 70419')]+text[text.index('parity 70419'):].replace('50 44 40','50 44 46'))))
        for a,b in [('50 44','nan 44'),('timing 70103','timing 70419'),
                    ('parity','missing'),('complete','complete\nmore')]:
            with self.assertRaises(ValueError):
                score(text.replace(a,b,1))
