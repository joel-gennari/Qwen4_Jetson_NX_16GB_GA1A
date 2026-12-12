#pragma once
#include "common.h"
#include <arm_neon.h>
#include <cmath>
#include <algorithm>
#include <functional>

namespace qwen4_compact {
// Only the default chain with a bounded change before top-k qualifies.
// Grammar, reasoning control and pre-sampled backends are guarded by the caller.
inline bool eligible(const common_params_sampling & p) {
    static const auto defaults = common_params_sampling{}.samplers;
    return p.samplers == defaults && p.temp == 0 && p.n_probs == 0 &&
        p.mirostat == 0 && p.penalty_repeat == 1 && p.penalty_freq == 0 &&
        p.penalty_present >= 0 && p.penalty_present <= 2 &&
        p.dry_multiplier == 0 && p.top_n_sigma < 0 && !p.backend_sampling &&
        p.logit_bias.empty() && !p.ignore_eos && p.dynatemp_range == 0;
}

// libstdc++ partial_sort fills the heap from the first k entries. Preserve the
// entire prefix and order. At least k prefix values survive suppression and
// have final logits >= floor. A later logit below floor cannot enter that heap.
// Use a strict bound to keep every tie. All retained tokens still go through
// the original sampler, including its frequency bookkeeping and top-k.
inline bool collect(const float * x, int n, int k, int suppressed, float presence,
                    std::vector<llama_token_data> & cur) {
    constexpr int prefix = 2048;
    if (n < 65536 || k < 1 || k > 128 || suppressed < 0 || suppressed > 64) return false;
    float scratch[prefix];
    for (int i=0;i<prefix;++i) {
        if (!std::isfinite(x[i])) return false;
        scratch[i] = x[i];
    }
    const int rank = k+suppressed-1;
    std::nth_element(scratch, scratch+rank, scratch+prefix, std::greater<float>());
    const float floor = scratch[rank] - presence;
    cur.resize(prefix);
    for (int i=0;i<prefix;++i) cur[i] = {i, x[i], 0.0f};
    int i = prefix;
    for (;i+16<=n;i+=16) {
        const auto ab = vmaxq_f32(vld1q_f32(x+i),vld1q_f32(x+i+4));
        const auto cd = vmaxq_f32(vld1q_f32(x+i+8),vld1q_f32(x+i+12));
        if (vmaxvq_f32(vmaxq_f32(ab,cd)) < floor) continue;
        for (int j=i;j<i+16;++j) {
            if (std::isnan(x[j])) return false;
            if (x[j]>=floor) cur.push_back({j,x[j],0.0f});
        }
        if (cur.size()>16384) return false;
    }
    for (;i<n;++i) {
        if (std::isnan(x[i])) return false;
        if (x[i]>=floor) cur.push_back({i,x[i],0.0f});
    }
    return true;
}
}
