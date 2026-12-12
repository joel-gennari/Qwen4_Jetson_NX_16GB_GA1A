from collections import Counter
from pathlib import Path
from random import Random
import re
import unittest

from build import spread
from score import qualified, score, select, weighted


def fixture():
    records = []
    for p in (0,1):
        for label in ('xs','s'):
            for n in (0,8,24,40):
                records.append(f'parity {label} {p} {n} 245760')
                if n < 24:
                    continue
                for r in range(20):
                    values = '100 93 89 85' if n==24 else '100 99 100 101'
                    records.append(f'timing {label} {p} {n} {r} {values}')
    return '\n'.join(records+['complete'])


def ownership(ids):
    # Mirror the reverse scan and check that each slot gets one writer.
    emitted = []
    pairs = 0
    for i,x in enumerate(ids):
        rank = 0
        nxt = -1
        for j in range(39,-1,-1):
            if ids[j] == x:
                if j < i:
                    rank += 1
                if j > i:
                    nxt = j
        if x < 0 or not rank%2:
            emitted.append((i,x))
            if x >= 0 and nxt >= 0:
                emitted.append((nxt,x))
                pairs += 1
    return sorted(emitted),pairs


class Down14(unittest.TestCase):
    def test_sign_bits(self):
        for b in range(256):
            self.assertEqual(spread(b),sum(4 << (4*k) for k in range(8) if b & (1<<k)))

    def test_assignments(self):
        src = (Path(__file__).parent/'probe.inc').read_text()
        seq = src.split('mixed[40] = {')[1].split('};')[0]
        ids = [int(x) for x in re.findall(r'\d+',seq)]
        self.assertEqual(len(Counter(ids)),24)
        self.assertEqual(ownership(ids)[1],12)
        for i in range(5):
            self.assertEqual(len(set(ids[i*8:i*8+8])),8)
        rng = Random(141113)
        for n in range(1,41):
            variants = [[rng.randrange(-2,n) for _ in range(40)],list(range(40)),[-2]*40,ids]
            for row in variants:
                rng.shuffle(row)
                got,pairs = ownership(row)
                self.assertEqual(got,list(enumerate(row)))
                self.assertEqual(pairs,sum(c//2 for x,c in Counter(row).items() if x>=0))

    def test_grouping_charged(self):
        src = (Path(__file__).parent/'probe.inc').read_text()
        launch = src.split('auto launch =')[1].split('#undef TILE')[0]
        self.assertEqual(launch.count('pair_routes<<<1,64>>>'),1)
        timed = src.split('cudaEventRecord(first)')[1].split('cudaEventRecord(last)')[0]
        self.assertIn('launch(m,stride,sy)',timed)

    def test_selection_and_replay(self):
        raw = fixture()
        self.assertEqual(qualified(score(raw)),{'xs':2,'s':2})
        self.assertEqual(qualified(score(raw.replace('100 93 89 85','100 95 96 85'))),{'xs':1,'s':1})
        changed = score(raw)
        changed[1,'xs',40] = (100,99,101,99)
        self.assertEqual(select(changed),{'xs':2,'s':2})
        self.assertFalse(qualified(changed))
        # A gain restricted to one in four layers must clear 5% overall.
        for gain,expected in [(19,{}),(20,{'xs':0,'s':2})]:
            rows = score(raw)
            for p in (0,1):
                rows[p,'xs',24]=(100,100,100,100)
                rows[p,'s',24]=(100,100,100-gain,100)
            self.assertEqual(weighted(rows,select(rows),0,24),(400,400-gain))
            self.assertEqual(qualified(rows),expected)

    def test_malformed(self):
        for old,new in [('0 245760','0 1'),(' 100 93',' 0 93'),(' 100 93',' 100 nan'),
                        ('xs 1 40 9 ','xs 1 40 8 '),('complete',''),('complete','complete\nother')]:
            with self.assertRaises(ValueError):
                score(fixture().replace(old,new,1))
