import random
import unittest

import build
from score import MODES, WEIGHTS, pairs, qualified, score


def rows():
    log = [f'resources {m} 64 1024 0' for m in range(10)]
    for p in range(2):
        for n in (0,*WEIGHTS,40):
            for skew in range(1+int(n in WEIGHTS)):
                log.append(f'parity {p} {n} {skew} {pairs(n,skew)} 184320')
                if n:
                    for r in range(20):
                        val = 100 if n==40 else 95
                        log.append(f'timing {p} {n} {skew} {r} 100 97 97 97 97 97 97 97 97 {val}')
    return '\n'.join(log+['complete'])


class Group15(unittest.TestCase):
    def test_replay(self):
        src = build.fixture()
        self.assertEqual(src.count('plan14<<<'),5)
        self.assertEqual(src.count('grouped15<'),18)
        self.assertIn('cudaGraphLaunch(exec[padded][m],0)',src)
        self.assertIn('cudaStreamBeginCapture(stream,',src)
        self.assertLess(src.index('cudaStreamEndCapture'),src.index('cudaMemcpy(ids,'))
        self.assertIn('for (int i=0; i<8; ++i) launch(m,false);',src)

    def test_no_distinct_slowdown(self):
        data = score(rows())
        self.assertEqual(qualified(data),[MODES[-1]])
        for k in [(0,40,0),(1,40,0),(0,24,0),(1,24,1),(1,16,1)]:
            bad = dict(data)
            bad[k] = data[k][:-1]+(101,)
            self.assertFalse(qualified(bad))
        with self.assertRaises(ValueError):
            score(rows().replace('184320','81920',1))

    def test_vote(self):
        rng = random.Random(1423)
        for n in range(1,41):
            ids = [rng.randint(-1,n-1) for _ in range(40)]
            writes = [0]*40
            for i,expert in enumerate(ids):
                lo = sum((v==expert)<<j for j,v in enumerate(ids[:32]))
                hi = sum((v==expert)<<j for j,v in enumerate(ids[32:]*4)) & 255
                mask = lo | hi<<32
                rank = (mask & ((1<<i)-1)).bit_count()
                after = mask & (-1<<(i+1))
                mate = (after & -after).bit_length()-1
                self.assertEqual(rank,ids[:i].count(expert))
                if expert >= 0 and rank&1:
                    continue
                writes[i]+=1
                if expert>=0 and mate!=-1:
                    self.assertEqual(mate,ids.index(expert,i+1))
                    writes[mate]+=1
            self.assertEqual(writes,[1]*40)

    def test_aligned_and_sign(self):
        buf = random.Random(2371).randbytes(132*64)
        for block in range(128):
            shift = 16*(1+block%2)
            for iqs in range(0,16,2):
                start = 4*(block//2*33 + block%2*16 + iqs)
                self.assertLessEqual(start+12, (block//2+1)*132)
                value = int.from_bytes(buf[start:start+12],'little') >> shift
                idx = 66*block+2+iqs*4
                self.assertEqual(value & (2**64-1), int.from_bytes(buf[idx:idx+8],'little'))
        for low in range(128):
            bits = low | (low.bit_count()%2)<<7
            flags = ((bits&85)*0x104104 & 0x04040404) | ((bits&170)*0x820820 & 0x40404040)
            self.assertEqual(flags,sum((bits>>i&1)<<(4*i+2) for i in range(8)))
