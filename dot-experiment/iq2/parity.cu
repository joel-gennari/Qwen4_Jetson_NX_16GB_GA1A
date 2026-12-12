// Synthetic SM87 check. No model files, llama context or inference server.
#include "mmvq.cuh"
#include "quantize.cuh"
#include "unary.cuh"
#include "vecdotq.cuh"
#include "packed.cuh"
#include "probe.cuh"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <type_traits>
#include <vector>

#define CHECK(call) do { \
    cudaError_t err = (call); \
    if (err != cudaSuccess) { std::fprintf(stderr, "%s: %s\n", #call, cudaGetErrorString(err)); std::exit(2); } \
} while (false)

constexpr int routes = 8, tokens = 4, blocks = 65536;
constexpr int bank = routes * tokens * 2048 * 512 / QK_K;

template<class T>
static T * allocate(size_t count, const T * src = nullptr) {
    T * result;
    CHECK(cudaMalloc(&result, count * sizeof(T)));
    if (src) CHECK(cudaMemcpy(result, src, count * sizeof(T), cudaMemcpyHostToDevice));
    return result;
}

// One thread per 32-weight dot. Match the same iqs offsets as MMVQ.
template<ggml_type type, class X>
static __global__ void compare_dot(const X * x, const block_q8_1 * y, int * bad) {
    const int i = blockIdx.x * blockDim.x + threadIdx.x;
    const int group = i / 8, lane = 2 * (i % 8);
    const auto * yi = y + 8 * group;
    constexpr auto orig = type == GGML_TYPE_IQ2_XXS ? vec_dot_iq2_xxs_q8_1 : vec_dot_iq2_xs_q8_1;
    constexpr auto fast = type == GGML_TYPE_IQ2_XXS ? packed_iq2_xxs : packed_iq2_xs;
    const float a = orig(x, yi, group, lane);
    const float b = fast(x, yi, group, lane);
    if (__float_as_uint(a) != __float_as_uint(b) || !isfinite(a)) {
        if (atomicAdd(bad, 1) == 0) printf("Dot mismatch at %d: %.9g vs %.9g\n", i, a, b);
    }
}

// Co-prime permutations of all magnitude indices and seven-bit signs, one per
// 8-weight group. Complete coverage in every lane before random timing inputs.
static void fill(block_iq2_xxs & x, unsigned i, std::mt19937 & rng) {
    for (unsigned j = 0; j < 8; ++j) {
        uint32_t grid = 0, signs = (rng() & 15u) << 28;
        for (unsigned k = 0; k < 4; ++k) {
            const unsigned pair = (i * 4789 + j * 769 + k * 257) & 32767;
            grid |= (pair & 255u) << (8*k);
            signs |= (pair >> 8) << (7*k);
        }
        std::memcpy(x.qs + 4*j, &grid, 4);
        std::memcpy(x.qs + 4*j + 2, &signs, 4);
    }
}

static void fill(block_iq2_xs & x, unsigned i, std::mt19937 & rng) {
    for (unsigned j = 0; j < 32; ++j) x.qs[j] = (i * 4789 + j * 769) & 65535;
    for (auto & a : x.scales) a = rng() & 255;
}

template<ggml_type type, bool gate, class X>
static void measure(const char * label, int cols, int rows, const X * x, const block_q8_1 * y, const int * ids) {
    const int count = rows * tokens * routes;
    float * a = allocate<float>(count);
    float * b = allocate<float>(count);
    ggml_cuda_mm_fusion_args_device fusion{};
    fusion.gate = gate ? x + bank : nullptr;
    fusion.glu_op = GGML_GLU_OP_SWIGLU;
    const unsigned nc = cols == 2048 ? 1 : routes;
    const uint3 div = make_uint3(1, nc == 1 ? 0 : 3, nc); // init_fastdiv_values for 1 and 8
    const dim3 grid(rows / 2, routes), threads(32, tokens);
    auto launch = [&](auto packed) {
#ifdef IQ2_HALF_WARP
        if constexpr (decltype(packed)::value) {
            iq2_down<type><<<grid, threads>>>(x, y, ids, b, cols/QK_K, nc*cols/QK8_1, routes*rows,
                                              rows*cols/QK_K, cols/QK8_1, rows, routes);
            return;
        }
#endif
        mul_mat_vec_q_moe<type, 2, gate, decltype(packed)::value><<<grid, threads>>>(
            x, y, ids, fusion, packed ? b : a, cols, div, rows, cols/QK_K, nc*cols/QK8_1, routes*rows,
            rows*cols/QK_K, cols/QK8_1, rows, tokens, routes);
    };
    launch(std::false_type{});
    launch(std::true_type{});
    CHECK(cudaGetLastError());
    std::vector<float> old(count), now(count);
    CHECK(cudaMemcpy(old.data(), a, count * sizeof(float), cudaMemcpyDeviceToHost));
    CHECK(cudaMemcpy(now.data(), b, count * sizeof(float), cudaMemcpyDeviceToHost));
    int bad = 0;
    for (int i = 0; i < count; ++i) {
        if (!std::isfinite(old[i]) || std::memcmp(&old[i], &now[i], sizeof(float))) ++bad;
    }
    std::printf("%s %d -> %d %s: %d/%d differing or nonfinite outputs\n",
                label, cols, rows, gate ? "fused" : "single", bad, count);
    if (bad) std::exit(1);
    cudaEvent_t start, end;
    CHECK(cudaEventCreate(&start));
    CHECK(cudaEventCreate(&end));
    auto timed = [&](auto packed) {
        CHECK(cudaEventRecord(start));
        constexpr int iters = 8;
        for (int i = 0; i < iters; ++i) launch(packed);
        CHECK(cudaEventRecord(end));
        CHECK(cudaEventSynchronize(end));
        float ms;
        CHECK(cudaEventElapsedTime(&ms, start, end));
        return ms * 1000 / iters;
    };
    std::vector<float> base, opt;
    for (int i = 0; i < 12; ++i) {
        const float first = i % 2 ? timed(std::true_type{}) : timed(std::false_type{});
        const float last = i % 2 ? timed(std::false_type{}) : timed(std::true_type{});
        if (i >= 2) {
            base.push_back(i % 2 ? last : first);
            opt.push_back(i % 2 ? first : last);
        }
    }
    auto median = [](std::vector<float> xs) {
        std::sort(xs.begin(), xs.end());
        return (xs[4] + xs[5]) / 2;
    };
    std::printf("  Median us/launch: upstream %.3f, packed %.3f, speed ratio %.3f\n",
                median(base), median(opt), median(base)/median(opt));
    std::printf("  Paired upstream/packed us:");
    for (size_t i = 0; i < base.size(); ++i) std::printf(" %.2f/%.2f", base[i], opt[i]);
    std::printf("\n");
    CHECK(cudaEventDestroy(start));
    CHECK(cudaEventDestroy(end));
    CHECK(cudaFree(a));
    CHECK(cudaFree(b));
}

template<ggml_type type, class X>
static void test(const char * label, std::mt19937 & rng, const int * ids) {
    std::vector<X> x(2*bank);
    std::vector<block_q8_1> y(8*blocks);
    if constexpr (type != GGML_TYPE_IQ2_S) {
        for (int i = 0; i < blocks; ++i) {
            fill(x[i], i, rng);
            x[i].d = __ushort_as_half(rng() % 0x7c00);
        }
    }
    for (auto & q : y) {
        q.ds = __halves2half2(__ushort_as_half(rng() % 0x7c00), __float2half(0.0f));
        const int mode = rng() % 16;
        for (auto & a : q.qs) a = mode == 0 ? -128 : mode == 1 ? 127 : mode == 2 ? 0 : int(rng() & 255) - 128;
    }
    X * dx = allocate<X>(x.size());
    auto * dy = allocate(y.size(), y.data());
    if constexpr (type != GGML_TYPE_IQ2_S) {
        CHECK(cudaMemcpy(dx, x.data(), blocks * sizeof(X), cudaMemcpyHostToDevice));
        int bad = 0;
        int * dbad = allocate(1, &bad);
        compare_dot<type><<<blocks*8/128,128>>>(dx, dy, dbad);
        CHECK(cudaGetLastError());
        CHECK(cudaMemcpy(&bad, dbad, sizeof(int), cudaMemcpyDeviceToHost));
        std::printf("%s: %d/%d differing or nonfinite 32-weight dot products\n", label, bad, blocks*8);
        if (bad) std::exit(1);
        CHECK(cudaFree(dbad));
    }

    // Fresh random operands for timing avoid structure from the coverage sweep.
    for (auto & row : x) {
        auto * bytes = reinterpret_cast<unsigned char *>(&row);
        for (size_t j = 0; j < sizeof(X); ++j) bytes[j] = rng() & 255u;
        row.d = __float2half(0.00005f * (1 + rng() % 12));
    }
    for (int i = 0; i < 512; ++i) {
        y[i].ds = __halves2half2(__float2half(0.001f), __float2half(0.0f));
        for (auto & a : y[i].qs) a = int(rng() & 255) - 128;
    }
    CHECK(cudaMemcpy(dx, x.data(), x.size()*sizeof(X), cudaMemcpyHostToDevice));
    CHECK(cudaMemcpy(dy, y.data(), 512*sizeof(block_q8_1), cudaMemcpyHostToDevice));
#ifndef IQ2_HALF_WARP
    if constexpr (type == GGML_TYPE_IQ2_XXS) {
        measure<type, false>(label, 2048, 512, dx, dy, ids);
        measure<type, true>(label, 2048, 512, dx, dy, ids);
    }
#endif
    measure<type, false>(label, 512, 2048, dx, dy, ids);
#ifdef IQ2_HALF_WARP
    // Cover each legal multi-token length with repeated and negative routes,
    // 1024-element padded activations and a non-dense route ID stride.
    constexpr int padded = 32, stride = routes + 2, rows = 2048, limit = 8;
    int varied[limit*stride];
    for (int i = 0; i < limit*stride; ++i) varied[i] = i%7 == 0 ? -1 : (i*13)%11;
    int * dv = allocate(limit*stride, varied);
    const int cap = rows*routes*limit;
    std::vector<float> ref(cap), now(cap);
    float * da = allocate<float>(cap), * db = allocate<float>(cap);
    int outputs = 0;
    for (int n = 2; n <= limit; ++n) {
        const dim3 grid(rows/2, routes), nt(32, n);
        const int size = rows*routes*n*sizeof(float);
        CHECK(cudaMemset(da, 0xff, size));
        CHECK(cudaMemset(db, 0xff, size));
        mul_mat_vec_q_moe<type, 2, false, false><<<grid, nt>>>(
            dx, dy, dv, ggml_cuda_mm_fusion_args_device{}, da, 512, make_uint3(1, 3, 8), rows, 2,
            padded*routes, routes*rows, rows*2, padded, rows, n, stride);
        iq2_down<type><<<grid, nt>>>(dx, dy, dv, db, 2, padded*routes, routes*rows,
                                     rows*2, padded, rows, stride);
        CHECK(cudaGetLastError());
        CHECK(cudaMemcpy(ref.data(), da, size, cudaMemcpyDeviceToHost));
        CHECK(cudaMemcpy(now.data(), db, size, cudaMemcpyDeviceToHost));
        for (int i = 0; i < n*rows*routes; ++i) {
            if (!std::isfinite(ref[i]) || std::memcmp(&ref[i], &now[i], sizeof(float))) {
                std::printf("Mismatch at %s n=%d output %d\n", label, n, i);
                std::exit(1);
            }
        }
        outputs += n*rows*routes;
    }
    std::printf("%s padded 2..8 positions: 0/%d differing or nonfinite outputs\n", label, outputs);
    CHECK(cudaFree(da));
    CHECK(cudaFree(db));
    CHECK(cudaFree(dv));
#endif
    CHECK(cudaFree(dx));
    CHECK(cudaFree(dy));
}

int main() {
#ifdef IQ2_ALL_DOWN
    std::puts("T3 down-only IQ2 half-warp kernel with upstream IQ2_S dot");
#elif defined(IQ2_HALF_WARP)
    std::puts("T2 down-only IQ2 half-warp kernel");
#endif
    std::mt19937 rng(121226);
    int ids[routes*tokens];
    for (int i = 0; i < routes*tokens; ++i) ids[i] = (i*13) % (routes*tokens);
    int * device_ids = allocate(routes*tokens, ids);
    test<GGML_TYPE_IQ2_XXS, block_iq2_xxs>("IQ2_XXS", rng, device_ids);
    test<GGML_TYPE_IQ2_XS, block_iq2_xs>("IQ2_XS", rng, device_ids);
#ifdef IQ2_ALL_DOWN
    test<GGML_TYPE_IQ2_S, block_iq2_s>("IQ2_S", rng, device_ids);
#endif
    CHECK(cudaFree(device_ids));
    return 0;
}
