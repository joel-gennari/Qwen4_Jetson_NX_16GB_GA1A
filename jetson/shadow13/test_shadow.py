from pathlib import Path
import subprocess
import tempfile
import unittest

from client import parse

HERE = Path(__file__).resolve().parent
ROUTE = b'qwen4_route=coding\n'
ROW = b'q4_shadow 4 2 1 0 0 0 0 1\n'
TIMINGS = dict(draft_n=4,draft_n_accepted=1,cache_n=0)


class Shadow(unittest.TestCase):
    def test_aggregate(self):
        counts = parse([ROUTE,ROW,b'q4_shadow 4 1 0 1 0 3 0 3\n'],
                       dict(TIMINGS,draft_n=8,draft_n_accepted=4))
        self.assertEqual(counts,dict(rounds=2, proposed=8,checked=3,accepted=4,
                                     recovered=1,lost=1,lost_prefix=3,invalid=0,neither=0))

    def test_incomplete_or_invalid(self):
        for lines in ([ROUTE], [ROW], [ROUTE,ROW,ROW],
                      [ROUTE,b'q4_shadow 4 1 0 1 0 3 0 1\n'],
                      [ROUTE,b'q4_shadow 4 1 0 0 0 0 1 1\n']):
            with self.assertRaises(ValueError):
                parse(lines,TIMINGS)

    def test_presence(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp)/'fixture'
            # Exercise cross-unit thread-local storage, newest-first ring, duplicate
            # presence, tied maximum, first divergence and actual lost suffix.
            (Path(tmp)/'draft.cpp').write_text('''#include "shadow.hpp"
void draft() {
    float ids[] = {2,3};
    float score[] = {2,1};
    shadow13::pending.append(ids,score,2);
}
''')
            (Path(tmp)/'target.cpp').write_text('''#include "shadow.hpp"
#include <cassert>
void draft();
struct ring {
    size_t capacity = 65;
    size_t size() const {return 65;}
    int rat(size_t i) const {return i<64?2:3;}
};
int main() {
    using namespace shadow13;
    draft();
    auto row = pending.rows[0];
    counts win, loss, tie, mismatch, short_ring, neither;
    win.observe(row,ring{},64,1.5,2,3);
    assert(win.recovered && win.checked==1);
    neither.observe(row,ring{},64,1.5,2,4);
    assert(neither.neither);
    loss.observe(row,ring{},64,1.5,2,2);
    loss.observe(row,ring{},64,1.5,2,3);
    assert(loss.lost && loss.checked==1 && !loss.recovered);
    mismatch.observe(row,ring{},64,1.5,3,2);
    short_ring.observe(row,ring{63},64,1.5,2,3);
    assert(short_ring.invalid && mismatch.invalid);
    row.logits[0]=2.5;
    tie.observe(row,ring{},64,1.5,2,3);
    assert(!tie.diverged && tie.checked==1);
    loss.finish(4,3);
    assert(pending.width==0);
}
''')
            subprocess.run(['c++','-std=c++17','-I',HERE,'draft.cpp','target.cpp','-o',exe],
                           cwd=tmp,check=True)
            result = subprocess.run([exe],capture_output=True,check=True)
            self.assertEqual(result.stderr,b'q4_shadow 4 1 0 1 0 3 0 3\n')
