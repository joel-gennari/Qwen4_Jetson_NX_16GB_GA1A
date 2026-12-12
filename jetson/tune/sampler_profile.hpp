#pragma once
#include "reasoning-budget.h"
#include <atomic>
#include <cstdio>
#include <time.h>

// Isolated profile build only. Never store tokens, logits or per-step events.
namespace qwen4_profile {
enum path { backend, compact, collect_failed, grammar, unsupported,
            idle, counting, waiting_utf8, forcing, done, unknown, paths };

inline path budget(const llama_sampler * sampler) {
    switch (common_reasoning_budget_get_state(sampler)) {
        case REASONING_BUDGET_IDLE:         return idle;
        case REASONING_BUDGET_COUNTING:     return counting;
        case REASONING_BUDGET_WAITING_UTF8: return waiting_utf8;
        case REASONING_BUDGET_FORCING:      return forcing;
        case REASONING_BUDGET_DONE:         return done;
        default:                            return unknown;
    }
}

using number = unsigned long long;
struct totals {
    std::atomic<number> calls{0}, cpu_ns{0}, errors{0};
};

struct report {
    totals rows[paths];
    ~report() {
        const char * names[] = {"backend", "compact", "collect_failed", "grammar", "unsupported",
                               "idle", "counting", "waiting_utf8", "forcing", "done", "unknown"};
        static_assert(sizeof(names)/sizeof(names[0]) == paths, "missing profile label");
        for (int i = 0; i < paths; ++i) {
            const auto & row = rows[i];
            if (row.calls.load()) {
                std::fprintf(stderr, "q4_sampler path=%s calls=%llu cpu_ns=%llu errors=%llu\n",
                             names[i], row.calls.load(), row.cpu_ns.load(), row.errors.load());
            }
        }
    }
};

// Process totals include speculative samples later rolled back by the caller.
// Accumulate outside sampler objects so cloning never duplicates prior events.
static report run;

inline number cpu_time() {
    timespec ts{};
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts) != 0) return 0;
    return number(ts.tv_sec) * 1000000000ULL + ts.tv_nsec;
}

struct sample {
    path route = backend;
    number start = cpu_time();
    ~sample() {
        const auto stop = cpu_time();
        auto & row = run.rows[route];
        ++row.calls;
        if (!start || stop < start) ++row.errors;
        else row.cpu_ns += stop - start;
    }
};
}
