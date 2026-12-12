"""Local fixture, no model, network, pinned checkout or ARM instructions required."""
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
BUILD = runpy.run_path(str(HERE/'build.py'))
PATCH = BUILD['sampler_patch']

BUDGET = """
enum state { REASONING_BUDGET_IDLE, REASONING_BUDGET_COUNTING,
    REASONING_BUDGET_WAITING_UTF8, REASONING_BUDGET_FORCING, REASONING_BUDGET_DONE };
struct llama_sampler { state phase; };
state common_reasoning_budget_get_state(const llama_sampler * s) { return s->phase; }
"""
COMPACT = """
#include <cstdint>
#include <vector>
struct options { bool allowed = true; int top_k = 1, penalty_present = 0; };
void llama_vocab_get_suppress_tokens(int, int32_t *) {}
namespace qwen4_compact {
    bool eligible(options p) { return p.allowed; }
    bool collect(bool ok, int, int, int, int, std::vector<int> & cur) {
        if (ok) cur.resize(1);
        return ok;
    }
}
"""
SOURCE = """
#include <cassert>
struct llama_context {};
struct sampler {
    bool grmr = false, logits = true;
    llama_sampler * rbudget = nullptr;
    options params;
    int n_vocab = 10, vocab = 0;
    std::vector<int> cur;
    struct { int * data; size_t size; int idx; bool sorted; } cur_p;
    void set_logits(struct llama_context * ctx, int idx) {
        if (idx == 0) {
            cur.resize(n_vocab);
        }
    }
};
void sample(sampler * gsmpl, int idx = 0) {
    llama_context * ctx = nullptr;
    gsmpl->set_logits(ctx, idx);
    if (!gsmpl->grmr) return;
    gsmpl->set_logits(ctx, idx);
}
int main() {
    sampler s;
    sample(&s, 1);
    sample(&s);
    assert(s.cur.size() == 1);
    s.logits = false;
    sample(&s);
    s.logits = true;
    llama_sampler b{};
    s.rbudget = &b;
    for (state v : { REASONING_BUDGET_IDLE, REASONING_BUDGET_COUNTING,
                     REASONING_BUDGET_COUNTING, REASONING_BUDGET_WAITING_UTF8,
                     REASONING_BUDGET_FORCING, REASONING_BUDGET_DONE }) {
        b.phase = v;
        sample(&s);
        assert(s.cur.size() == 10);
    }
    s.params.allowed = false;
    sample(&s);
    s.grmr = true;
    sample(&s);
}
"""


class Profile(unittest.TestCase):
    def test_opt_in_and_anchors(self):
        self.assertNotIn('trace', PATCH(SOURCE))
        self.assertIn('!grmr && !rbudget &&', PATCH(SOURCE, profile=True))
        with self.assertRaises(ValueError):
            PATCH(SOURCE.replace('gsmpl->set_logits', 'other'), profile=True)
        with self.assertRaises(ValueError):
            BUILD['main']('sampler-profile', 'compact')
        subprocess.run(['bash', '-n', HERE/'sampler_trial'], check=True)

    def test_counts_and_cpu_clock(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path/'reasoning-budget.h').write_text(BUDGET)
            (path/'compact.hpp').write_text(COMPACT)
            (path/'sample.cpp').write_text(PATCH(SOURCE, profile=True))
            subprocess.run(['c++', '-std=c++17', '-I', path, '-I', HERE, 'sample.cpp',
                            '-o', 'sample'], cwd=path, check=True)
            result = subprocess.run([path/'sample'], text=True, capture_output=True, check=True)
        self.assertEqual(result.stdout, '')
        rows = {}
        for line in result.stderr.splitlines():
            match = re.fullmatch(r'q4_sampler path=([a-z0-9_]+) calls=(\d+) cpu_ns=\d+ errors=0', line)
            self.assertIsNotNone(match)
            self.assertNotIn(match[1], rows)
            rows[match[1]] = int(match[2])
        self.assertEqual(rows, dict(backend=1, compact=1, collect_failed=1, grammar=1,
                                    unsupported=1, idle=1, counting=2, waiting_utf8=1,
                                    forcing=1, done=1))
