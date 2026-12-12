// Compare the upstream device function directly with the replacement on the same blocks.
#include "vecdotq.cuh"
#include "packed.cuh"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

#define CUDA_CHECK_DOT(call) do { \
    cudaError_t err = (call); \
    if (err != cudaSuccess) { std::fprintf(stderr, "%s: %s\n", #call, cudaGetErrorString(err)); return 2; } \
} while (false)

static __global__ void compare_dot(const block_iq1_m *x, const block_q8_1 *y, int *bad) {
    const int i = blockIdx.x * blockDim.x + threadIdx.x;
    const int group = i / 8, lane = i % 8;
    const float a = vec_dot_iq1_m_q8_1(x, y + 8 * group, group, lane);
    const float b = dot_packed_iq1_m(x, y + 8 * group, group, lane);
    if (__float_as_uint(a) != __float_as_uint(b) || !isfinite(a)) {
        if (atomicAdd(bad, 1) == 0) {
            printf("Mismatch at %d, old %.9g, new %.9g\n", i, a, b);
        }
    }
}

int main() {
    constexpr int n = 16384;
    std::vector<block_iq1_m> x(n);
    std::vector<block_q8_1> y(8 * n);
    std::mt19937 rng(122612);
    // Each of the four indexed loads sees all 4096 grid/shift combinations
    // at every lane. The remaining blocks sample independent random indices.
    for (int i = 0; i < n; ++i) {
        for (int j = 0; j < 32; ++j) {
            const int index = i < 4096 ? ((i + 503*j) & 4095) : (rng() & 4095);
            x[i].qs[j] = index & 255;
            x[i].qh[j/2] |= (index >> 8) << (4 * (j % 2));
        }
        const unsigned scale = i == 0 ? 0 : (rng() % 0x7c00);
        for (int j = 0; j < 4; ++j) {
            const uint16_t s = (rng() & 4095) | (((scale >> (4*j)) & 15) << 12);
            std::memcpy(x[i].scales + 2*j, &s, sizeof(s));
        }
        for (int j = 0; j < 8; ++j) {
            auto & q = y[8*i + j];
            const uint16_t d = (rng() % 0x7c00);
            q.ds = __halves2half2(__ushort_as_half(d), __float2half(0.0f));
            for (auto & a : q.qs) {
                a = i < 4096 ? int(rng() & 255) - 128 :
                    i < 5120 ? -128 : i < 6144 ? 127 : i < 7168 ? 0 : int(rng() & 255) - 128;
            }
        }
    }
    block_iq1_m *dx;
    block_q8_1 *dy;
    int *dbad, bad;
    CUDA_CHECK_DOT(cudaMalloc(&dx, n * sizeof(*dx)));
    CUDA_CHECK_DOT(cudaMalloc(&dy, 8*n * sizeof(*dy)));
    CUDA_CHECK_DOT(cudaMalloc(&dbad, sizeof(int)));
    CUDA_CHECK_DOT(cudaMemcpy(dx, x.data(), n * sizeof(*dx), cudaMemcpyHostToDevice));
    CUDA_CHECK_DOT(cudaMemcpy(dy, y.data(), 8*n * sizeof(*dy), cudaMemcpyHostToDevice));
    CUDA_CHECK_DOT(cudaMemset(dbad, 0, sizeof(int)));
    compare_dot<<<8*n/128,128>>>(dx, dy, dbad);
    CUDA_CHECK_DOT(cudaGetLastError());
    CUDA_CHECK_DOT(cudaMemcpy(&bad, dbad, sizeof(int), cudaMemcpyDeviceToHost));
    std::printf("%d bit mismatches or nonfinite outputs in %d IQ1_M device dot products\n", bad, 8*n);
    return bad != 0;
}
