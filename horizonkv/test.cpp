#include "hkv.h"
#include "ggml-cpu.h"
#include <cstdio>
#include <chrono>
#include <vector>
#include <memory>

static void check(bool condition) {
    if (!condition) throw std::runtime_error("HKV check failed");
}
template<class F> static void rejects(F f) {
    try { f(); } catch (const std::runtime_error &) { return; }
    throw std::runtime_error("accepted invalid state");
}

// Reproducible, non-periodic per-cell source, independent of storage order.
static float sample(unsigned pos, unsigned d, unsigned stream) {
    unsigned x = (pos * 65537 + d) ^ (stream * 0x9e3779b9u);
    x ^= x >> 16;
    x *= 0x7feb352d;
    x ^= x >> 15;
    x *= 0x846ca68b;
    x ^= x >> 16;
    return float(x % 20001) / 10000 - 1;
}

static void fill(int pos, float * k, float * v) {
    for (int i = 0; i < 512; ++i) {
        k[i] = sample(pos, i, 1);
        v[i] = sample(pos, i, 2);
    }
}

static void run(int previous, int batch, int width) {
    auto ptr = std::make_unique<hkv::Layer>();
    auto & layer = *ptr;
    float key[512], value[512];
    for (int p = 0; p < previous; ++p) {
        fill(p, key, value);
        layer.append(p, key, value);
    }
    ggml_context * ctx = ggml_init({size_t(64) << 20, nullptr, false});
    auto * q = ggml_new_tensor_3d(ctx, GGML_TYPE_F32, 256, 16, batch);
    auto * k = ggml_new_tensor_3d(ctx, GGML_TYPE_F32, 256, 2, batch);
    auto * v = ggml_dup_tensor(ctx, k);
    auto * ids = ggml_new_tensor_1d(ctx, GGML_TYPE_I64, batch);
    const int n = width == 2048 ? 2304 : 256;
    auto * rows = ggml_new_tensor_2d(ctx, GGML_TYPE_I32, n, batch);
    auto * selected = static_cast<int32_t *>(rows->data);
    std::fill_n(selected, n*batch, -1);
    for (int b = 0; b < batch; ++b) {
        const int p = previous+b;
        static_cast<int64_t *>(ids->data)[b] = p;
        fill(p, static_cast<float *>(k->data)+b*512, static_cast<float *>(v->data)+b*512);
        for (int j = 0; j < 4096; ++j) static_cast<float *>(q->data)[b*4096+j] = sample(p,j,3);
        for (int j = 0; j < width; ++j) selected[b*n+j] = (j/4)*32+j%4;
        for (int j = 0; j <= p%4; ++j) selected[b*n+width+j] = p-p%4+j;
    }
    auto * result = hkv::attention(ctx, &layer, q, k, v, ids, rows, 1.f/16, ((previous+batch+255)/256)*256);
    auto * graph = ggml_new_graph(ctx);
    ggml_build_forward_expand(graph, result);
    check(ggml_graph_compute_with_ctx(ctx, graph, 2) == GGML_STATUS_SUCCESS);
    double err = 0, ref = 0, peak = 0;
    for (int b = 0; b < batch; ++b) for (int head = 0; head < 16; ++head) {
        const int offset = (b*16+head)*256;
        double accum[256]{}, sum = 0;
        for (int j = 0; j < n; ++j) {
            int p = selected[b*n+j];
            if (p < 0) continue;
            const int base = (head/8)*256;
            double dot = 0;
            for (int d = 0; d < 256; ++d)
                dot += double(sample(p,base+d,1))*static_cast<float *>(q->data)[offset+d];
            const double weight = std::exp(dot/16);
            sum += weight;
            for (int d = 0; d < 256; ++d) accum[d] += weight*sample(p,base+d,2);
        }
        for (int d = 0; d < 256; ++d) {
            double expected = accum[d]/sum;
            double delta = static_cast<float *>(result->data)[offset+d]-expected;
            peak = std::max(peak, std::abs(delta));
            err += delta*delta;
            ref += expected*expected;
        }
    }
    std::printf("prefix=%d batch=%d picks=%d reads=%zu relative_L2=%.6f max_abs=%.6f\n",
                previous,batch,width,layer.reads,std::sqrt(err/ref),peak);
    check(std::sqrt(err/ref) < 0.01 && peak < 0.01);
    check(layer.next == previous+batch);
    if (previous > 512) {
        check(layer.reads == size_t(width/4));
        std::vector<hkv::Half> packed(n*1025);
        layer.gather(selected, n, packed.data(), packed.data()+n*512, packed.data()+n*1024);
        check(layer.reads == size_t(width/4));
    }
    if (previous == 65536) {
        // Advance a sorted 512-block selection by 32 blocks each step. LRU
        // should read only the new blocks, including after many evictions.
        std::vector<hkv::Half> packed(n*1025);
        for (int shift : {0, 32, 512}) {
            const auto start = std::chrono::steady_clock::now();
            const auto before = layer.reads;
            for (int step = 0; step < 8; ++step) {
                const int first = (step+1)*shift;
                for (int j = 0; j < width; ++j) {
                    selected[j] = shift == 512 ? 32768 + step*width + j : (first+j/4)*32+j%4;
                }
                layer.gather(selected, n, packed.data(), packed.data()+n*512, packed.data()+n*1024);
                for (int j : {0, 127, 2047}) {
                    const float x = ggml_fp16_to_fp32(packed[j*256]);
                    check(std::abs(x - sample(selected[j], 0, 1)) < 0.005f);
                }
            }
            const auto ms = std::chrono::duration<double, std::milli>(
                std::chrono::steady_clock::now()-start).count();
            check(layer.reads-before == size_t(shift*8));
            std::printf("64K changed_blocks=%d reads=%zu steps=8 gather_ms=%.3f\n",
                        shift, layer.reads-before, ms);
        }
    }
    ggml_free(ctx);
}

int main() {
    ggml_cpu_init();
    check(hkv::enabled());
    run(0, 3, 0);
    run(1024, 8, 64);
    run(65536, 1, 2048);
    auto ptr = std::make_unique<hkv::Layer>();
    auto & layer = *ptr;
    float zeros[512]{};
    rejects([&]{ layer.append(1, zeros, zeros); });
    for (int i = 0; i < 516; ++i) layer.append(i, zeros, zeros);
    check(layer.lookup(128).data[1][1][1][1] == 0);
    check(ftruncate(layer.fd, 0) == 0);
    rejects([&]{ layer.lookup(0); });
    rejects([&]{ layer.lookup(129); });
    layer.reset();
    rejects([&]{ layer.lookup(0); });
    layer.append(0, zeros, zeros);
    hkv::Half out[512]{}, mask;
    for (int32_t cell : {-2, -1, 1}) rejects([&]{ layer.gather(&cell, 1, out, out, &mask); });
    zeros[0] = NAN;
    rejects([&]{ layer.append(1, zeros, zeros); });
    std::puts("guard checks passed");
}
