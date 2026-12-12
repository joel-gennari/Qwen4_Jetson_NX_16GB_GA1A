#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstddef>
#include <cstdint>

// One greedy sequence and one speculative round on the server thread.
// Copy the selected lattice row, never keep a borrowed pointer into a graph.
namespace shadow13 {
struct lattice_row {
    std::array<int32_t,128> ids{};
    std::array<float,128> logits{};
    int count = 0;
    bool valid = false;

    void capture(const float * tokens, const float * scores, int k) {
        valid = false;
        if (k < 1 || k > int(ids.size())) return;
        for (int i = 0; i < k; ++i) {
            if (!(tokens[i] >= 0 && tokens[i] < 248320 && std::floor(tokens[i]) == tokens[i])
                    || !std::isfinite(scores[i])) return;
            ids[i] = int32_t(tokens[i]);
            logits[i] = scores[i];
        }
        count = k;
        valid = true;
    }
};

struct block {
    std::array<lattice_row,4> rows{};
    int width = 0;
    void append(const float * ids, const float * scores, int k) {
        if (width < 4) rows[width++].capture(ids,scores,k);
    }
};
inline thread_local block pending;

struct counts {
    int checked = 0, recovered = 0, lost = 0, neither = 0, invalid = 0;
    int lost_prefix = 0;
    bool diverged = false;

    template<class History>
    void observe(const lattice_row & row, const History & history, int window, float penalty,
                 int32_t original, int32_t target) {
        if (invalid) return;
        if (diverged) return;
        if (!row.valid || window <= 0 || size_t(window) > history.capacity || penalty != 1.5f) {
            invalid = 1;
            return;
        }
        const size_t n = std::min(history.size(),size_t(window));
        int best = 0, raw = 0;
        float value = 0;
        for (int k = 0; k < row.count; ++k) {
            float x = row.logits[k];
            for (size_t j = 0; j < n; ++j) {
                if (history.rat(j) == row.ids[k]) {
                    x -= penalty; // Presence is charged once per distinct token.
                    break;
                }
            }
            if (k == 0 || x > value) { best = k; value = x; }
            if (row.logits[k] > row.logits[raw]) raw = k;
        }
        if (row.ids[raw] != original) { invalid = 1; return; }
        ++checked;
        if (row.ids[best] == original) return;
        diverged = true;
        if (original == target) { lost = 1; lost_prefix = 1; }
        else if (row.ids[best] == target) recovered = 1;
        else neither = 1;
    }

    void finish(int width, int accepted) {
        if (lost) lost_prefix = accepted - checked + 1;
        std::fprintf(stderr,"q4_shadow %d %d %d %d %d %d %d %d\n",
                     width,checked,recovered,lost,neither,lost_prefix,invalid,accepted);
        pending = {};
    }
};
}
