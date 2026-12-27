#pragma once
#include "hkv.h"
#include "ggml-backend.h"

namespace hkv {
// The small ring is solely for the 4096-cell synthetic graph.
struct Hybrid : Layer {
    int hot = 0, spare = 0;
    ggml_tensor * bank[2]{};
    int cursor = 0, peak = 0;
    size_t fetched = 0;
    std::vector<int32_t> slots;
    static constexpr int bytes = 544; // 512 values in 16 Q8_0 blocks
    struct Page { char data[2][4*bytes]; };

    void init(int capacity, ggml_tensor * k, ggml_tensor * v) {
        GGML_ASSERT(capacity == 4096 || capacity == 131072);
        hot = capacity/2;
        spare = hot/2;
        bank[0] = k;
        bank[1] = v;
        for (auto * t : bank)
            GGML_ASSERT(t && t->type == GGML_TYPE_Q8_0 && t->nb[1] == bytes && t->ne[1] == hot+spare);
        slots.resize(hot/4);
        reset_ring();
    }
    void reset_ring() {
        reset();
        cursor = hot;
        peak = fetched = 0;
    }
    ~Hybrid() {
        if (fd >= 0) std::fprintf(stderr, "Hybrid end=%d reads=%zu peak=%d\n", cursor, fetched, peak);
    }
    void io(Page & p, int block, bool write) {
        size_t off = 0;
        while (off < sizeof p) {
            char * ptr = reinterpret_cast<char *>(&p)+off;
            auto pos = block*sizeof p+off;
            auto n = write ? pwrite(fd, ptr, sizeof p-off, pos) : pread(fd, ptr, sizeof p-off, pos);
            if (n < 0 && errno == EINTR) continue;
            if (n <= 0) throw std::runtime_error("hybrid page transfer");
            off += n;
        }
    }
    void stage(ggml_tensor * out) {
        auto * ids = static_cast<const int64_t *>(out->src[0]->data);
        auto * rows = static_cast<const int32_t *>(out->src[1]->data);
        auto * dst = static_cast<int32_t *>(out->data);
        int n = ggml_nelements(out->src[0]);
        GGML_ASSERT(n > 0 && n <= 256 && cursor+n <= 2*hot);
        if (fd < 0) open_file();
        // Capture all four original rows before the first overwrite in a block.
        for (int i=0; i<n; ++i, ++cursor) {
            GGML_ASSERT(ids[i] == cursor);
            int old = cursor-hot;
            *dst++ = old;
            if (old%4 == 0) {
                Page p;
                for (int j=0;j<2;++j)
                    ggml_backend_tensor_get(bank[j], p.data[j], old*bytes, 4*bytes);
                io(p, old/4, true);
            }
        }
        std::fill(slots.begin(), slots.end(), -1);
        std::vector<int> needed;
        for (int i=0; i<ggml_nelements(out->src[1]); ++i) {
            int id = rows[i];
            GGML_ASSERT(id >= -1 && id < cursor);
            if (id < 0 || id >= cursor-hot) {
                *dst++ = id%hot;
                continue;
            }
            int & slot = slots[id/4];
            if (slot < 0) {
                slot = 4*int(needed.size());
                GGML_ASSERT(slot < spare && "cold union exceeds staging capacity");
                needed.push_back(id/4);
            }
            *dst++ = hot+slot+id%4;
        }
        peak = std::max(peak, int(needed.size())*4);
        fetched += needed.size();
        if (needed.empty()) return;
        size_t len = needed.size()*4*bytes;
        std::vector<char> buf(2*len);
        for (size_t i=0; i<needed.size(); ++i) {
            Page p;
            io(p, needed[i], false);
            for (int j=0;j<2;++j) std::memcpy(buf.data()+j*len+i*4*bytes,p.data[j],4*bytes);
        }
        for (int j=0;j<2;++j) ggml_backend_tensor_set(bank[j],buf.data()+j*len,hot*bytes,len);
    }
};

inline void remap(ggml_tensor * out, int ith, int, void * user) {
    if (ith) return;
    try { static_cast<Hybrid *>(user)->stage(out); }
    catch (const std::exception & e) { GGML_ABORT("hybrid: %s", e.what()); }
}

inline ggml_tensor * wrap(ggml_context * ctx, Hybrid * ring, ggml_tensor * ids, ggml_tensor *& rows) {
    GGML_ASSERT(rows && rows->type == GGML_TYPE_I32 && ids->type == GGML_TYPE_I64);
    GGML_ASSERT(ggml_is_contiguous(ids) && ggml_is_contiguous(rows));
    const auto n = ggml_nelements(ids);
    ggml_tensor * args[] = {ids,rows};
    auto * both = ggml_custom_4d(ctx, GGML_TYPE_I32, n+ggml_nelements(rows),1,1,1,args,2,remap,1,ring);
    rows = ggml_view_2d(ctx,both,rows->ne[0],rows->ne[1],rows->nb[1],n*sizeof(int32_t));
    return ggml_view_1d(ctx,both,n,0);
}
}
