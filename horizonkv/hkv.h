#pragma once

#include "ggml.h"
#include <algorithm>
#include <array>
#include <cerrno>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <map>
#include <list>
#include <unordered_map>
#include <stdexcept>
#include <string>
#include <sys/stat.h>
#include <unistd.h>

namespace hkv {
inline const char * directory() {
    static const std::string dir = std::getenv("GA1A_HKV_DIR") ? std::getenv("GA1A_HKV_DIR") : "";
    return dir.c_str();
}
inline bool enabled() { return directory()[0] != 0; }

using Half = ggml_fp16_t;
// HKV Qwen4 cold format. Axes are K/V, head, token, channel.
struct Block {
    int8_t data[2][2][4][256];
    Half scale[2][2][4];
};
static_assert(sizeof(Block) == 4128, "incompatible HKV layout");

inline void encode(Block & page, int t, int kv, const float * src) {
    for (int h = 0; h < 2; ++h, src += 256) {
        float maxabs = 0;
        for (int d = 0; d < 256; ++d) {
            if (!std::isfinite(src[d])) throw std::runtime_error("invalid KV");
            maxabs = std::max(maxabs, std::abs(src[d]));
        }
        Half & s = page.scale[kv][h][t];
        s = ggml_fp32_to_fp16(std::max(0x1p-24f, maxabs / 127.f));
        const float scale = ggml_fp16_to_fp32(s);
        if (!std::isfinite(scale)) throw std::runtime_error("KV out of range");
        for (int d = 0; d < 256; ++d) {
            const float x = std::nearbyint(src[d] / scale);
            page.data[kv][h][t][d] = int8_t(std::max(-127.f, std::min(127.f, x)));
        }
    }
}

struct Layer {
    int fd = -1;
    int64_t next = 0;
    size_t reads = 0;
    Block pending{};
    // Preserve the latest 512 tokens at native precision. Keep one complete
    // sparse selection in a separate LRU so strided picks cannot evict each other.
    Half recent[512][2][512];
    using Entry = std::pair<int64_t, Block>;
    std::list<Entry> cold;
    std::unordered_map<int64_t, std::list<Entry>::iterator> tags;
    Layer() = default;
    Layer(const Layer &) = delete;
    Layer & operator=(const Layer &) = delete;
    ~Layer() { reset(); }
    void reset() {
        if (fd >= 0) close(fd);
        fd = -1;
        next = reads = 0;
        tags.clear();
        cold.clear();
    }
    void open_file() {
        struct stat st{};
        if (directory()[0] != '/' || lstat(directory(), &st) || !S_ISDIR(st.st_mode)
            || st.st_uid != geteuid() || (st.st_mode & 077))
            throw std::runtime_error("HKV requires an absolute private directory");
        std::string name = std::string(directory()) + "/layer.XXXXXX";
        fd = mkstemp(&name[0]);
        if (fd < 0 || unlink(name.c_str()) || fcntl(fd, F_SETFD, FD_CLOEXEC))
            throw std::runtime_error("HKV scratch creation failed");
#ifdef F_NOCACHE
        if (fcntl(fd, F_NOCACHE, 1)) throw std::runtime_error("F_NOCACHE failed");
#endif
    }
    void transfer(Block & page, int64_t id, bool write) {
        char * p = reinterpret_cast<char *>(&page);
        size_t done = 0;
        while (done < sizeof(Block)) {
            const off_t offset = id * sizeof(Block) + done;
            const auto n = write ? pwrite(fd, p + done, sizeof(Block)-done, offset)
                                 : pread(fd, p + done, sizeof(Block)-done, offset);
            if (n < 0 && errno == EINTR) continue;
            if (n <= 0) throw std::runtime_error("HKV incomplete block transfer");
            done += n;
        }
    }
    void append(int64_t cell, const float * k, const float * v) {
        if (cell != next || cell >= 1048576) throw std::runtime_error("HKV requires contiguous append");
        encode(pending, cell % 4, 0, k);
        encode(pending, cell % 4, 1, v);
        if (cell % 4 == 3) {
            if (fd < 0) open_file();
            const auto id = cell / 4;
            transfer(pending, id, true);
#if defined(__linux__)
            // Best effort only. Dirty pages may remain cached by Linux.
            if ((id+1) % 128 == 0)
                posix_fadvise(fd, (id-127)*sizeof(Block), 128*sizeof(Block), POSIX_FADV_DONTNEED);
#endif
        }
        ggml_fp32_to_fp16_row(k, recent[cell%512][0], 512);
        ggml_fp32_to_fp16_row(v, recent[cell%512][1], 512);
        ++next;
    }
    const Block & lookup(int64_t id) {
        if (id < 0 || id >= (next+3)/4) throw std::runtime_error("HKV missing block");
        if (id == next / 4) return pending;
        auto found = tags.find(id);
        if (found != tags.end()) {
            cold.splice(cold.begin(), cold, found->second);
        } else {
            Block page;
            transfer(page, id, false);
            ++reads;
            if (cold.size() == 512) {
                tags.erase(cold.back().first);
                cold.pop_back();
            }
            cold.emplace_front(id, page);
            tags.emplace(id, cold.begin());
        }
        return cold.front().second;
    }
    // Pack K, V as [query, head, selected row, channel], then an additive mask.
    void gather(const int32_t * rows, int n, Half * k, Half * v, Half * mask) {
        int valid = 0;
        for (int i = 0; i < n; ++i) {
            const int cell = rows[i];
            if (cell < -1 || cell >= next) throw std::runtime_error("invalid HKV selection");
            mask[i] = ggml_fp32_to_fp16(cell == -1 ? -INFINITY : 0.f);
            if (cell == -1) continue;
            ++valid;
            if (next-cell <= 512) {
                for (int h = 0; h < 2; ++h) {
                    const auto & row = recent[cell%512];
                    std::copy_n(row[0]+h*256, 256, k+(h*n+i)*256);
                    std::copy_n(row[1]+h*256, 256, v+(h*n+i)*256);
                }
                continue;
            }
            const auto & b = lookup(cell / 4);
            for (int kv = 0; kv < 2; ++kv) for (int h = 0; h < 2; ++h) {
                const float s = ggml_fp16_to_fp32(b.scale[kv][h][cell % 4]);
                float tmp[256];
                for (int d = 0; d < 256; ++d) tmp[d] = s * b.data[kv][h][cell % 4][d];
                ggml_fp32_to_fp16_row(tmp, (kv ? v : k) + (h*n + i)*256, 256);
            }
        }
        if (!valid) throw std::runtime_error("empty HKV selection");
    }
};

inline void stage(ggml_tensor * out, int ith, int, void * user) {
    if (ith) return;
    auto & layer = *static_cast<Layer *>(user);
    const auto * rows = out->src[3];
    const int n = rows->ne[0], batch = rows->ne[1];
    Half * base = static_cast<Half *>(out->data);
    std::memset(base, 0, ggml_nbytes(out));
    try {
        for (int i = 0; i < batch; ++i) {
            layer.append(static_cast<int64_t *>(out->src[2]->data)[i],
                         static_cast<float *>(out->src[0]->data) + i*512,
                         static_cast<float *>(out->src[1]->data) + i*512);
            layer.gather(static_cast<int32_t *>(rows->data) + n*i, n,
                         base + i*n*512, base + (batch+i)*n*512, base + (batch*1024+i)*n);
        }
    } catch (const std::exception & e) {
        GGML_ABORT("HKV staging failed: %s", e.what());
    }
}

inline ggml_tensor * attention(ggml_context * ctx, Layer * layer, ggml_tensor * q, ggml_tensor * k,
        ggml_tensor * v, ggml_tensor * ids, ggml_tensor * rows, float scale) {
    const int64_t n = rows->ne[0], batch = rows->ne[1];
    GGML_ASSERT(batch >= 1 && batch <= 8 && n <= 2304 && n % 256 == 0);
    GGML_ASSERT(rows->type == GGML_TYPE_I32 && ids->type == GGML_TYPE_I64);
    GGML_ASSERT(ggml_nelements(ids) == batch && ggml_nelements(rows) == n*batch);
    GGML_ASSERT(ggml_is_contiguous(rows) && ggml_is_contiguous(ids));
    GGML_ASSERT(q->ne[0] == 256 && q->ne[1] == 16 && ggml_nelements(q) == batch*4096);
    for (auto * t : {k,v}) {
        GGML_ASSERT(t->type == GGML_TYPE_F32 && ggml_nelements(t) == batch*512);
    }
    ggml_tensor * args[] = {ggml_cont(ctx, k), ggml_cont(ctx, v), ids, rows};
    auto * data = ggml_custom_4d(ctx, GGML_TYPE_F16, n*1025*batch, 1, 1, 1, args, 4, stage, 1, layer);
    const size_t stride = n*256*sizeof(Half);
    auto view = [&](size_t offset) {
        return ggml_view_4d(ctx, data, 256, n, 2, batch, 256*sizeof(Half), stride, 2*stride, offset);
    };
    auto * mask = ggml_view_4d(ctx, data, n, 1, 1, batch, n*2, n*2, n*2, 4*batch*stride);
    auto * query = ggml_reshape_4d(ctx, ggml_cont(ctx, q), 256, 1, 16, batch);
    auto * result = ggml_flash_attn_ext(ctx, query, view(0), view(2*batch*stride), mask, scale, 0, 0);
    return ggml_reshape_2d(ctx, result, 4096, batch);
}
} // namespace hkv
