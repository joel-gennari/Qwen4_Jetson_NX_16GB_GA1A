// Private, server-only ELF interposer. No tensor or sampler data is inspected.
// ABI follows the pinned llama.cpp headers and libcudart.so.12 on AArch64.
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <dlfcn.h>
#include <execinfo.h>
#include <fcntl.h>
#include <initializer_list>
#include <link.h>
#include <unistd.h>

namespace {
using u64 = uint64_t;
constexpr unsigned limit = 131072, traces = 4096, depth = 24;
struct Mark { u64 wall, cpu; };
struct Event {
    const char *kind;
    unsigned lane, stack;
    Mark enter, leave, resume;
};
struct Stack { void *pc[depth]; int n; };
struct Module { uintptr_t base, start, end; const char *id; };
Event records[limit];
Stack stacks[traces];
Module modules[24];
unsigned nmodules;
std::atomic<unsigned> used{}, captured{}, lanes{};
std::atomic<bool> failed{};
thread_local unsigned lane;
int output = -1;

u64 ns(clockid_t clock) {
    timespec t{};
    if (clock_gettime(clock, &t)) failed = true;
    return u64(t.tv_sec)*1000000000 + t.tv_nsec;
}
Mark mark() { return {ns(CLOCK_MONOTONIC), ns(CLOCK_THREAD_CPUTIME_ID)}; }

int load(dl_phdr_info *so, size_t, void *) {
    const char *file = strrchr(so->dlpi_name, '/');
    file = file ? file + 1 : so->dlpi_name;
    const char *id = nullptr;
    if (!strcmp(file,"libggml-cuda.so.1") || !strcmp(file,"candidate.so")) id = "cuda";
    if (!strcmp(file,"libggml-base.so.1")) id = "base";
    if (!strcmp(file,"libllama.so.1")) id = "model";
    if (!strcmp(file,"libllama-common.so.1")) id = "common";
    if (!strcmp(file,"libllama-server-impl.so")) id = "server";
    if (!id) return 0;
    for (int i=0; i<so->dlpi_phnum; ++i) {
        const auto &p = so->dlpi_phdr[i];
        if (p.p_type != PT_LOAD || !(p.p_flags & PF_X)) continue;
        uintptr_t lo = so->dlpi_addr + p.p_vaddr;
        if (nmodules == 24) { failed = true; return 1; }
        modules[nmodules++] = {so->dlpi_addr, lo, lo + p.p_memsz, id};
    }
    return 0;
}

__attribute__((constructor)) void start() {
    const char *path = getenv("ISTA128_TRACE");
    if (!path || *path != '/') return;
    output = open(path,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if (output < 0) _exit(122);
    dl_iterate_phdr(load, nullptr);
    void *warm[4];
    backtrace(warm,4);  // load unwinding support before recording
}
__attribute__((destructor)) void finish() {
    if (output < 0) return;
    FILE *fp = fdopen(output,"w");
    if (!fp) return;
    const unsigned n = used.load();
    if (!failed && n && n <= limit && captured <= traces) {
        fprintf(fp,"ista128-v1 %u\n", n);
        for (unsigned i=0; i<n; ++i) {
            const auto &e = records[i];
            fprintf(fp,"%s %u", e.kind, e.lane);
            for (auto t : {e.enter,e.leave,e.resume}) {
                fprintf(fp," %llu %llu",(unsigned long long)t.wall,(unsigned long long)t.cpu);
            }
            if (e.stack) {
                auto &s = stacks[e.stack-1];
                for (int j=1; j<s.n; ++j) {
                    uintptr_t pc = uintptr_t(s.pc[j])-1; // inside the calling instruction
                    for (unsigned k=0; k<nmodules; ++k) {
                        const auto &m = modules[k];
                        if (pc >= m.start && pc < m.end)
                            fprintf(fp," %s:%zx",m.id,size_t(pc-m.base));
                    }
                }
            }
            fputc('\n',fp);
        }
        fputs("done\n",fp);
    } else fputs("invalid\n",fp);
    fclose(fp);
}

template<class T> T real(const char *name) {
    void *p = dlsym(RTLD_NEXT,name);
    if (!p) _exit(123);  // never simulate a missing entry point
    return reinterpret_cast<T>(p);
}
struct Span {
    Event *e = nullptr;
    bool stack;
    explicit Span(const char *kind, bool unwind=false):stack(unwind) {
        if (output < 0 || !lane || !kind) return;
        auto i = used.fetch_add(1,std::memory_order_relaxed);
        if (i >= limit) { failed = true; return; }
        e = &records[i];
        e->kind = kind;
        e->lane = lane;
        e->enter = mark();
    }
    ~Span() {
        if (!e) return;
        e->leave = mark();
        if (stack) {
            auto i = captured.fetch_add(1,std::memory_order_relaxed);
            if (i >= traces) { failed = true; return; }
            e->stack = i+1;
            stacks[i].n = backtrace(stacks[i].pc,depth);
        }
        e->resume = stack ? mark() : e->leave;
    }
};
void activate() {
    if (!lane && output >= 0) lane = 1 + lanes.fetch_add(1,std::memory_order_relaxed);
}
}

struct common_speculative;
struct common_batch;
void common_speculative_draft(common_speculative *spec) {
    static const auto call = real<decltype(&common_speculative_draft)>("_Z24common_speculative_draftP18common_speculative");
    activate();
    Span s("draft");
    call(spec);
}
bool common_speculative_process(common_speculative *spec, const common_batch &batch) {
    static const auto call = real<decltype(&common_speculative_process)>("_Z26common_speculative_processP18common_speculativeRK12common_batch");
    Span s("inject");
    return call(spec,batch);
}

extern "C" {
struct llama_batch_ext;
struct llama_context;
enum llama_process_type { encode, decode };
int32_t llama_process(llama_context *ctx, llama_process_type type, llama_batch_ext *batch) {
    static const auto call = real<decltype(&llama_process)>("llama_process");
    activate();
    Span s("process");
    return call(ctx,type,batch);
}
float *llama_get_embeddings_nextn(llama_context *ctx) {
    static const auto call = real<decltype(&llama_get_embeddings_nextn)>("llama_get_embeddings_nextn");
    Span s("selector");
    return call(ctx);
}

// The CUDA handle types are opaque. These entry points return a 32-bit status.
struct CUstream_st;
struct CUevent_st;
struct CUgraphExec_st;
int cudaMemcpyAsync(void *dst, const void *src, size_t n, int kind, CUstream_st *stream) {
    static const auto call = real<decltype(&cudaMemcpyAsync)>("cudaMemcpyAsync");
    bool pick = n == 40960 && (kind == 1 || kind == 2);
    Span s(pick ? (kind == 1 ? "up" : "down") : nullptr,pick);
    return call(dst,src,n,kind,stream);
}
int cudaStreamSynchronize(CUstream_st *stream) {
    static const auto call = real<decltype(&cudaStreamSynchronize)>("cudaStreamSynchronize");
    Span s("stream_sync");
    return call(stream);
}
int cudaEventSynchronize(CUevent_st *event) {
    static const auto call = real<decltype(&cudaEventSynchronize)>("cudaEventSynchronize");
    Span s("event_sync");
    return call(event);
}
int cudaDeviceSynchronize() {
    static const auto call = real<decltype(&cudaDeviceSynchronize)>("cudaDeviceSynchronize");
    Span s("device_sync");
    return call();
}
int cudaGraphLaunch(CUgraphExec_st *graph, CUstream_st *stream) {
    static const auto call = real<decltype(&cudaGraphLaunch)>("cudaGraphLaunch");
    Span s("graph");
    return call(graph,stream);
}
}

// These four hot calls have dynamic jump slots in the pinned shortlist library.
// C++ references pass as pointers, and 'this' is the leading argument. No
// structures are copied or decoded. An ABI change requires requalification.
extern "C" {
#define UBATCH "_ZN13llama_context14process_ubatchERK12llama_ubatch14llm_graph_typeP22llama_memory_context_iR11ggml_status"
#define INPUTS "_ZN16llm_graph_result10set_inputsEPK12llama_ubatch"
#define BUILD "_ZNK11llama_model11build_graphERK16llm_graph_params"
void *ubatch128(void *, const void *, int, void *, void *) asm(UBATCH);
void *ubatch128(void *ctx, const void *batch, int type, void *memory, void *status) {
    static const auto call = real<decltype(&ubatch128)>(UBATCH);
    Span s("ubatch");
    return call(ctx,batch,type,memory,status);
}
void inputs128(void *, const void *) asm(INPUTS);
void inputs128(void *result, const void *batch) {
    static const auto call = real<decltype(&inputs128)>(INPUTS);
    Span s("inputs");
    call(result,batch);
}
void *build128(const void *, const void *) asm(BUILD);
void *build128(const void *model, const void *params) {
    static const auto call = real<decltype(&build128)>(BUILD);
    Span s("build");
    return call(model,params);
}
bool ggml_backend_sched_alloc_graph(void *sched, void *graph) {
    static const auto call = real<decltype(&ggml_backend_sched_alloc_graph)>("ggml_backend_sched_alloc_graph");
    Span s("alloc");
    return call(sched,graph);
}
}
