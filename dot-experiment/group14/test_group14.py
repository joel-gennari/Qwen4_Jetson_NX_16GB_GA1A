from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from score import MODES, WEIGHTS, pairs, qualified, score

HERE = Path(__file__).resolve().parent


def fixture():
    rows = [f'resources {i} 72 1536 0' for i in range(5)]
    for p in range(2):
        for n in (0,*WEIGHTS,40):
            for skew in range(1+int(n in WEIGHTS)):
                rows.append(f'parity {p} {n} {skew} {pairs(n,skew)} 81920')
                if n:
                    for r in range(20):
                        value = 100 if n==40 else 95
                        rows.append(f'timing {p} {n} {skew} {r} 100 {value} 98 101 104')
    return '\n'.join(rows+['complete'])


class Group(unittest.TestCase):
    def test_gate(self):
        data = score(fixture())
        self.assertEqual(qualified(data),[MODES[0]])
        for key in [(1,40,0),(0,24,0),(1,24,1),(0,16,1)]:
            changed = dict(data)
            changed[key] = (100,101,98,101,104)
            self.assertFalse(qualified(changed))
        for text in (fixture()[:-3],fixture().replace('81920','81919',1),
                     fixture().replace('timing 1 40 0 19','timing 1 40 0 17')):
            with self.assertRaises(ValueError):
                score(text)

    def test_histogram(self):
        path = HERE.parents[1]/'results/2026-12-12/lab-13/reuse/counts.jsonl'
        buckets = Counter()
        for event in map(json.loads,path.read_text().splitlines()):
            for hist in event.get('histogram',{}).values():
                for n,v in hist.items():
                    buckets[min(32,max(16,4*((int(n)+2)//4)))] += v
        self.assertEqual(dict(buckets),WEIGHTS)
        self.assertEqual(pairs(24,0),16)
        self.assertEqual(pairs(24,1),8)
        self.assertEqual(pairs(40,0),0)

    def test_plan(self):
        # Simulate the CUDA load and plan phases separately across the block barrier.
        src = (HERE/'group.cuh').read_text().split('static __device__')[0]
        cpp = '''
#include <cassert>
#include <cstdint>
#include <random>
#define __global__
#define __shared__ static
#define __syncthreads() if (load) return
static bool load;
struct {int x;} threadIdx;
struct int2 { int x, y; };
static int2 make_int2(int x,int y) {return {x,y};}
'''+src+'''
int main() {
    int32_t input[50];
    int2 out[40];
    std::mt19937 gen(1324);
    for (int stride=8; stride<=10; ++stride) {
        for (int n=1; n<=40; ++n) {
            int counts[40]={}, writes[40]={};
            for (auto &v:input) v=gen()%13 ? int(gen()%n) : -1;
            for (bool first: {true,false}) {
                load=first;
                for (int t=0;t<64;++t) { threadIdx.x=t; plan14(input,stride,out); }
            }
            int paired=0;
            for (int i=0;i<40;++i) {
                int id=out[i].x, j=out[i].y;
                assert(id==input[i/8*stride+i%8]);
                if (id>=0) counts[id]++;
                else assert(j==-1);
                if (j==-2) continue;
                writes[i]++;
                if (j==-1) continue;
                assert(j>i && j<40 && out[j].x==id && out[j].y==-2);
                writes[j]++;
                paired++;
            }
            for (int r:writes) assert(r==1);
            for (int k:counts) paired-=k/2;
            assert(paired==0);
        }
    }
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp)/'plan'
            subprocess.run(['c++','-std=c++17','-x','c++','-','-o',exe],input=cpp,text=True,check=True)
            subprocess.run([exe],check=True)
