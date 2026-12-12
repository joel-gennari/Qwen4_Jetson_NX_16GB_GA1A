from pathlib import Path
import subprocess
import tempfile
import unittest
import build
import client


HERE = Path(__file__).resolve().parent


class Prefix(unittest.TestCase):
    def test_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp)/'lattice'
            cpp = '''
#include "prefix.hpp"
#include <cassert>
#include <limits>
int main() {
    using namespace prefix15;
    // Greedy prefers candidate zero. Candidate one leads to a predictable suffix.
    float data[4][6] = {
        {10,11,0.1,0,0,0},
        {20,21,0,0,0,20},
        {30,31,0,0,0,20},
        {40,41,0,0,0,20}
    };
    plan proposal;
    assert(evaluate(proposal,data[0],6,2));
    for (int i=0;i<4;++i) {
        assert(proposal.raw[i]==(i+1)*10);
        assert(proposal.alternative[i]==(i+1)*10+1);
    }
    pending=proposal;
    pending.elapsed_ns=100;
    counts loss,win,neither,mismatch;
    loss.observe(0,10,10);
    loss.observe(1,20,21);
    assert(loss.lost && !loss.recovered && loss.checked==1);
    win.observe(0,10,11);
    assert(win.recovered && !win.lost);
    neither.observe(0,10,12);
    assert(neither.neither);
    mismatch.observe(0,15,11);
    assert(mismatch.invalid);
    loss.finish(4,3);
    assert(pending.width_seen==0);
    // Last position has no future payoff, so a tie keeps the greedy winner.
    for (auto & row:data) for (int j=2;j<6;++j) row[j]=0;
    assert(evaluate(proposal,data[0],6,2));
    for (int i=0;i<4;++i) assert(proposal.raw[i]==proposal.alternative[i]);
    assert(!evaluate(proposal,data[0],5,2));
    assert(!evaluate(proposal,data[0],6,0));
    data[2][4]=std::numeric_limits<float>::quiet_NaN();
    assert(!evaluate(proposal,data[0],6,2));
    data[2][4]=0;
    data[3][0]=1.5f;
    assert(!evaluate(proposal,data[0],6,2));
}
'''
            subprocess.run(['c++','-std=c++17','-I',HERE,'-x','c++','-','-o',exe],
                           input=cpp,text=True,check=True)
            proc = subprocess.run([exe],capture_output=True,check=True)
            lines = [b'qwen4_route=coding\n']+proc.stderr.splitlines()
            t = dict(cache_n=0,draft_n=4,draft_n_accepted=3,predicted_n=5,predicted_ms=100)
            row = client.parse(lines,t)
            self.assertEqual((row['scoring_ns'],row['lost_prefix']),(100,3))
            for bad in (lines[:-1], lines+lines[-1:], lines[:-1]+[b'q4_prefix_ns 0']):
                with self.assertRaises(ValueError):
                    client.parse(bad,t)

    def test_gate(self):
        rows = [dict(case=k,rounds=250,tokens=1000,recovered=12,lost_prefix=1,
                     scoring_ns=1_000_000,generation_ns=30_000_000_000) for k in client.REF]
        result = client.summarize(rows)
        self.assertTrue(result['eligible'])
        self.assertEqual(result['summary']['original']['base_ns'],60_000_000_000)
        rows[1]['scoring_ns']=100_000_000
        result = client.summarize(rows)
        self.assertFalse(result['eligible'])
        self.assertTrue(result['summary']['original']['eligible'])
        self.assertFalse(result['summary']['fresh']['eligible'])
        rows[1]['scoring_ns']=1_000_000
        rows[0]['lost_prefix']=4
        self.assertFalse(client.summarize(rows)['eligible'])
        with self.assertRaises(ValueError):
            client.summarize(rows[:-1])

    def test_source(self):
        original = '''struct common_speculative_impl_draft_dflash2 final {
            int32_t predecessor = 0;
                result.push_back((llama_token) row[predecessor]);
};
// LiliCorr:'''
        result = build.draft(original)
        self.assertEqual(result.count('result.push_back((llama_token) row[predecessor]);'),1)
        self.assertEqual(result.count('prefix15::observe_lattice'),1)
        self.assertNotIn('pending.append',result)
        with self.assertRaises(ValueError):
            build.draft(original.replace('predecessor = 0','predecessor = 1'))
