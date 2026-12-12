#pragma once
#include "../shadow13/shadow.hpp"
#include <chrono>

namespace prefix15 {
constexpr int width = 4, max_k = 128;
struct plan {
    int32_t raw[width]{}, alternative[width]{};
    int width_seen = 0;
    long long elapsed_ns = 0;
};
inline thread_local plan pending;

// The first selector row is conditioned on the anchor (predecessor zero).
// Subsequent positions have one score vector per predecessor candidate.
inline bool evaluate(plan & out, const float * lattice, int stride, int k) {
    if (!lattice || k < 1 || k > max_k || stride < k*(k+1)) return false;
    double value[2][max_k] = {};
    int pick[width][max_k];
    int greedy[width][max_k];
    for (int i=width-1; i>=0; --i) {
        const float * row = lattice + size_t(i)*stride;
        for (int j=0; j<k; ++j) {
            if (!(row[j]>=0 && row[j]<248320 && std::floor(row[j])==row[j])) return false;
        }
        const double * future = value[(i+1)%2];
        for (int p=0; p<(i ? k : 1); ++p) {
            const float * scores = row + k + p*k;
            const int raw = int(std::max_element(scores,scores+k)-scores);
            double sum = 0, best = -1;
            int choice = raw;
            for (int j=0; j<k; ++j) {
                if (!std::isfinite(scores[j])) return false;
                const double weight = std::exp(double(scores[j])-scores[raw]);
                sum += weight;
                const double expected = weight*(1.0 + future[j]);
                if (expected > best || (expected == best && j == raw)) {
                    best = expected;
                    choice = j;
                }
            }
            value[i%2][p] = best/sum;
            pick[i][p] = choice;
            greedy[i][p] = raw;
        }
    }
    int p = 0, q = 0;
    for (int i=0; i<width; ++i) {
        const float * row = lattice + size_t(i)*stride;
        p = greedy[i][p];
        q = pick[i][q];
        out.raw[i] = int32_t(row[p]);
        out.alternative[i] = int32_t(row[q]);
    }
    out.width_seen = width;
    return true;
}

inline void observe_lattice(const float * lattice, int stride, int k) {
    using clock = std::chrono::steady_clock;
    const auto start = clock::now();
    pending = {};
    if (!evaluate(pending,lattice,stride,k)) return;
    pending.elapsed_ns = std::chrono::duration_cast<std::chrono::nanoseconds>(clock::now()-start).count();
}

// Never write a shadow choice into the actual draft or alter the verifier state.
struct counts : shadow13::counts {
    void observe(int i, int32_t original, int32_t target) {
        if (invalid || diverged) return;
        if (pending.raw[i] != original) { invalid=1; return; }
        ++checked;
        const auto alt = pending.alternative[i];
        if (alt == original) return;
        diverged = true;
        if (original == target) lost=1;
        else if (alt == target) recovered=1;
        else neither=1;
    }
    void finish(int proposed, int accepted) {
        if (proposed != width || pending.width_seen != width || pending.elapsed_ns <= 0) invalid=1;
        shadow13::counts::finish(proposed,accepted);
        std::fprintf(stderr,"q4_prefix_ns %lld\n",pending.elapsed_ns);
        pending = {};
    }
};
}
