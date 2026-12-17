// Private single-slot DFlash2 experiment. Do not change llama_context's ABI.
#include <mutex>
#include <cstdio>
namespace {
struct draft_state130 {
    std::array<llm_graph_result_ptr, 2> results;
    llm_graph_result * active = nullptr;
    ggml_backend_sched_ptr scheduler;
    unsigned attempts = 0;
    unsigned hits = 0;
};

// One state per context, shared across calls even if the serving thread changes.
// As in llama_context itself, callers serialize access to a particular context.
std::mutex registry130;
std::unordered_map<llama_context *, std::unique_ptr<draft_state130>> states130;

static draft_state130 & state130(llama_context * ctx) {
    std::lock_guard<std::mutex> lock(registry130);
    auto & p = states130[ctx];
    if (!p) p = std::make_unique<draft_state130>();
    return *p;
}

static void discard130(llama_context * ctx) {
    std::unique_ptr<draft_state130> old;
    {
        std::lock_guard<std::mutex> lock(registry130);
        auto it = states130.find(ctx);
        if (it == states130.end()) return;
        old = std::move(it->second);
        states130.erase(it);
    }
    std::fprintf(stderr, "ISTA130 totals %u %u\n", old->hits, old->attempts);
    if (old->scheduler) ggml_backend_sched_synchronize(old->scheduler.get());
}

struct scoped130 {
    draft_state130 * alt;
    ggml_backend_sched_ptr & sched;
    std::array<llm_graph_result_ptr, 2> & results;
    llm_graph_result * & active;

    void exchange() {
        if (!alt) return;
        sched.swap(alt->scheduler);
        results.swap(alt->results);
        std::swap(active, alt->active);
    }

    scoped130(draft_state130 * other, ggml_backend_sched_ptr & s,
              std::array<llm_graph_result_ptr, 2> & g, llm_graph_result * & a)
        : alt(other), sched(s), results(g), active(a) { exchange(); }
    scoped130(const scoped130 &) = delete;
    scoped130 & operator=(const scoped130 &) = delete;
    ~scoped130() { exchange(); }
};
}
