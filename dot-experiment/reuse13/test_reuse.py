import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from build import commands, patch
from client import GROUPS, LAYOUT, REFERENCE, parse, summarize

HERE = Path(__file__).resolve().parent
ROUTE = b'qwen4_route=coding\n'


def log(distinct=28):
    return ROUTE + b'q4_reuse13_capture\n'*40 + b''.join(
        f'q4_reuse13 {i} 1 {distinct}\n'.encode()*(2*n) for i,n in enumerate(LAYOUT))


class Reuse(unittest.TestCase):
    def test_counter(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp)/'check'
            subprocess.run(['c++','-std=c++17','-I',HERE,'-x','c++','-','-o',exe],input=r'''
#include "observe.cuh"
#include <cassert>
int main() {
    int32_t ids[45] = {};
    for (int t=0;t<5;++t) {
        for (int i=0;i<8;++i) ids[t*9+i] = 248+i;
        ids[t*9+8] = -1;
    }
    assert(distinct13(ids,9)==8);
    for (int t=0;t<5;++t)
        for (int i=0;i<8;++i) ids[t*9+i]=8*t+i;
    assert(distinct13(ids,9)==40);
    for (int t=0;t<5;++t)
        for (int i=0;i<8;++i) ids[t*9+i]=4*t+i;
    assert(distinct13(ids,9)==24);
    assert(distinct13(ids,7)==-1);
    ids[0]=1;
    assert(distinct13(ids,9)==-1);
    ids[0]=256;
    assert(distinct13(ids,9)==-1);
    ids[0]=-1;
    assert(distinct13(ids,9)==-1);
}
''',text=True,check=True)
            subprocess.run([exe],check=True)

    def test_graph_and_layout(self):
        self.assertEqual(parse(log(),2)['graph_executions'],80)
        for bad in [log(7), log(41), log()[:-2], log().replace(b'coding',b'edits'),
                    log().replace(b'0 1 28',b'1 1 28',1),
                    log()+b'q4_reuse13_capture\n'*40,
                    log().replace(b' 1 28',b' 0 28')]:
            with self.assertRaises(ValueError):
                parse(bad,2)

    def test_independent_gate(self):
        records = [dict(case=key,**parse(log(),2)) for key in REFERENCE]
        self.assertTrue(summarize(records)['eligible'])
        records[-1].update(parse(log(29),2))
        result = summarize(records)
        self.assertFalse(result['eligible'])
        self.assertTrue(result['summary']['original']['eligible'])
        with self.assertRaises(ValueError):
            summarize(records[::-1])

    def test_reference(self):
        data = {}
        for f in sorted((HERE.parents[1]/'results/2026-12-12/lab-12/depth4').glob('*.jsonl')):
            for r in map(json.loads,f.read_text().splitlines()):
                if r['arm']=='B' and r['case'] in REFERENCE:
                    self.assertEqual((r['gpu'],r['depth'],r['finish']),('five12/five',4,'stop'))
                    data[r['case']] = dict(sha256=r['sha256'],**{
                        k:r['timings'][k] for k in REFERENCE[r['case']] if k != 'sha256'})
        self.assertEqual(data,REFERENCE)
        baseline = json.loads((HERE.parents[1]/'portability/baseline.json').read_text())
        shapes = baseline['target']['expert_shapes']
        self.assertEqual(tuple(shapes[f'ffn_down_exps {k.upper()} 512x2048x256'] for k in GROUPS),LAYOUT)

    def test_build(self):
        value = ('nvcc -DGGML_CUDA_USE_GRAPHS -arch=sm_87 -I/old -c mmvq.cu -o mmvq.o\n'
                 'g++ -o /old/candidate.so /old/mmvq.o')
        cc,ld = commands(value,Path('/old'),Path('/fresh'))
        self.assertIn('-I/fresh',cc)
        self.assertEqual(ld[2:],['/fresh/candidate.so','/fresh/mmvq.o'])
        with self.assertRaises(ValueError):
            commands(value.replace('-DGGML_CUDA_USE_GRAPHS',''),Path('/old'),Path('/fresh'))
        anchor = '    const int64_t ids_stride = ids ? ids->nb[1] / ggml_type_size(ids->type) : 0;'
        self.assertEqual(patch(anchor).count('reuse13_enqueue('),1)
        with self.assertRaises(ValueError):
            patch(anchor*2)
