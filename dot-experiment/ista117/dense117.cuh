// Fixed 5-position unfused IQ4_XS. A warp owns one output row, preserving
// both original warp subtotals, lane order and the parity-specific shuffle.
template<int K, int warps, int resident, bool stage, bool vector_load>
static __global__ void __launch_bounds__(32*warps,resident) dense117(
        const block_iq4_xs * __restrict__ x, const block_q8_1 * __restrict__ y,
        float * __restrict__ dst, int sx, int sy, int sd) {
    static_assert(K == 2048 || K == 4096);
    static_assert(sizeof(block_iq4_xs) == 136 && sizeof(block_q8_1) == 36);
    constexpr int blocks = K / 256;
    constexpr int words = 9 * K / 32;
    const int lane = threadIdx.x, row = blockIdx.x*warps + threadIdx.y;
    const int sub = lane & 7;
    ggml_cuda_pdl_sync();
    __shared__ uint32_t scratch[stage ? 5*words : 1];
    if constexpr (stage) {
        for (int i = 32*threadIdx.y+lane; i < 5*words; i += 32*warps) {
            scratch[i] = reinterpret_cast<const uint32_t *>(y + (i/words)*sy)[i%words];
        }
        __syncthreads();
    }
    float partial[2][5] = {};
#pragma unroll
    for (int halfwarp = 0; halfwarp < 2; ++halfwarp) {
#pragma unroll
        for (int b = 0; b < blocks; b += 8) {
            const int k = b + 4*halfwarp + (lane>>3);
            const block_iq4_xs &w = x[row*sx+k];
            const int lo = (w.scales_l[sub/2] >> (4*(sub&1))) & 15;
            const int hi = (w.scales_h >> (2*sub)) & 3;
            const int ls = (lo | (hi<<4)) - 32;
            int2 decoded[4];
#pragma unroll
            for (int i = 0; i < 4; ++i) {
                int q;
                if constexpr (vector_load) {
                    const int2 pair = reinterpret_cast<const int2 *>(w.qs)[2*sub+i/2];
                    q = (i&1) ? pair.y : pair.x;
                } else {
                    q = get_int_b4(w.qs,4*sub+i);
                }
                decoded[i] = get_int_from_table_16(q, kvalues_iq4nl);
            }
#pragma unroll
            for (int j = 0; j < 5; ++j) {
                const auto * a = stage ? reinterpret_cast<const block_q8_1 *>(scratch) + j*(K/32) : y+j*sy;
                const block_q8_1 &v = a[8*k+sub];
                int sum = 0;
#pragma unroll
                for (int i = 0; i < 4; ++i) {
                    sum = ggml_cuda_dp4a(decoded[i].x, get_int_b4(v.qs,i), sum);
                    sum = ggml_cuda_dp4a(decoded[i].y, get_int_b4(v.qs,i+4), sum);
                }
                const float d = __half2float(w.d) * __low2float(v.ds);
                partial[halfwarp][j] += d * float(sum * ls);
            }
        }
    }
#pragma unroll
    for (int j = 0; j < 5; ++j) {
        float r = partial[0][j] + partial[1][j];
        r = (row & 1) ? warp_reduce_sum<32>(r) : warp_reduce_sum<32,true>(r);
        if (lane == (row & 1)) dst[j*sd+row] = r;
    }
    ggml_cuda_pdl_lc();
}
