// One CTA computes 16 rows and five columns. An integer MMA handles
// 32 coefficients at once. Keep the native K-order for float rescaling.
template<int K, int warps, int resident, bool stagex, bool stagey>
static __global__ void __launch_bounds__(32*warps,resident) dense119(
        const block_iq4_xs * __restrict__ x, const block_q8_1 * __restrict__ y,
        float * __restrict__ dst, int sx, int sy, int sd) {
    static_assert(K == 2048 || K == 4096);
    static_assert(warps == 4 || warps == 8 || warps == 16);
    static_assert(sizeof(block_iq4_xs) == 136 && sizeof(block_q8_1) == 36);
    constexpr int parts = 32/warps, blocks = K/256, nx = blocks*34, ny = (K/32)*9;
    const int lane = threadIdx.x, warp = threadIdx.y, idx = 32*warp+lane;
    const int row0 = blockIdx.x*16, group = lane/4, t = lane%4;
    ggml_cuda_pdl_sync();
    __shared__ uint32_t weights[stagex ? 16*nx : 1];
    __shared__ uint32_t vectors[stagey ? 5*ny : 1];
    __shared__ float sums[warps][80];
    if constexpr (stagex) {
        for (int i=idx;i<16*nx;i+=32*warps)
            weights[i] = reinterpret_cast<const uint32_t *>(x+(row0+i/nx)*sx)[i%nx];
    }
    if constexpr (stagey) {
        for (int i=idx;i<5*ny;i+=32*warps)
            vectors[i] = reinterpret_cast<const uint32_t *>(y+(i/ny)*sy)[i%ny];
    }
    if constexpr (stagex || stagey) __syncthreads();

    float piece[parts][4] = {};
#pragma unroll
    for (int i=0;i<parts;++i) {
        const int logical = warp+i*warps, sub = logical%8;
#pragma unroll
        for (int h=0;h<2;++h) {
            float acc[4] = {};
#pragma unroll
            for (int b=0;b<blocks;b+=8) {
                const int k = b+4*h+(logical/8);
                int2 a[2];
                float d[2];
                int scale[2];
#pragma unroll
                for (int r=0;r<2;++r) {
                    const int row = group+8*r;
                    const block_iq4_xs * base = stagex ?
                        reinterpret_cast<const block_iq4_xs *>(weights)+row*blocks : x+(row0+row)*sx;
                    const auto &w = base[k];
                    a[r] = get_int_from_table_16(get_int_b4(w.qs,4*sub+t),kvalues_iq4nl);
                    const int lo = (w.scales_l[sub/2] >> (4*(sub&1))) & 15;
                    scale[r] = lo + 16*((w.scales_h >> (2*sub)) & 3) - 32;
                    d[r] = __half2float(w.d);
                }
                // Columns 5 to 7 are unused. Duplicate a valid column for padding.
                const int col = group < 5 ? group : 0;
                const auto * vec = stagey ? reinterpret_cast<const block_q8_1 *>(vectors)+col*(K/32) : y+col*sy;
                const auto &v = vec[k*8+sub];
                const float ds = __low2float(v.ds);
                int c[4] = {};
#if __CUDA_ARCH__ >= 800
                asm("mma.sync.aligned.m16n8k32.row.col.s32.s8.s8.s32 "
                    "{%0,%1,%2,%3}, {%4,%5,%6,%7}, {%8,%9}, {%0,%1,%2,%3};"
                    : "+r"(c[0]), "+r"(c[1]), "+r"(c[2]), "+r"(c[3])
                    : "r"(a[0].x), "r"(a[1].x), "r"(a[0].y), "r"(a[1].y),
                      "r"(get_int_b4(v.qs,t)), "r"(get_int_b4(v.qs,t+4)));
#endif
#pragma unroll
                for (int j=0;j<2;++j) {
                    const float dy = __shfl_sync(0xffffffffu,ds,4*(2*t+j));
#pragma unroll
                    for (int r=0;r<2;++r)
                        acc[2*r+j] += (d[r]*dy)*float(c[2*r+j]*scale[r]);
                }
            }
#pragma unroll
            for (int p=0;p<4;++p) piece[i][p] += acc[p];
        }
    }
#pragma unroll
    for (int off=parts/2;off;off/=2) {
#pragma unroll
        for (int i=0;i<off;++i) {
#pragma unroll
            for (int p=0;p<4;++p) piece[i][p] += piece[i+off][p];
        }
    }
#pragma unroll
    for (int p=0;p<4;++p) {
        const int col = 2*t+p%2, row = group+8*(p/2);
        if (col<5) sums[warp][16*col+row] = piece[0][p];
    }
    __syncthreads();
    if (idx<80) {
        float total[warps];
#pragma unroll
        for (int i=0;i<warps;++i) total[i]=sums[i][idx];
#pragma unroll
        for (int off=warps/2;off;off/=2) {
#pragma unroll
            for (int i=0;i<off;++i) total[i]+=total[i+off];
        }
        dst[(idx/16)*sd+row0+idx%16] = total[0];
    }
    ggml_cuda_pdl_lc();
}
