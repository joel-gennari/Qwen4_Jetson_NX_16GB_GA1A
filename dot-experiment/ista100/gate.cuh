// One block owns a row tile of one expert assignment, optionally a second
// occurrence of the same expert. Match the native two-step warp reduction.
template<bool pair, bool local, int steps>
static __device__ __forceinline__ void swiglu100(
        const void * up, const void * gate, const block_q8_1 * a, const block_q8_1 * b,
        const uint32_t * table, int base, float * first, float * second) {
    const int lane = threadIdx.x;
    float u[2] = {}, g[2] = {}, v[2] = {}, h[2] = {};
#pragma unroll steps
    for (int step = 0; step < 2; ++step) {
        const int bx = (lane >> 3) + 4*step;
        const auto * y = a + 8*bx;
        const auto * z = b + 8*bx;
#pragma unroll
        for (int i = 0; i < 2; ++i) {
            const int ib = base + i*8 + bx;
            const float2 x = decode71<GGML_TYPE_IQ2_XS,pair,local>(up,y,z,ib,lane & 7,table);
            const float2 w = decode71<GGML_TYPE_IQ2_XS,pair,local>(gate,y,z,ib,lane & 7,table);
            u[i] += x.x;
            g[i] += w.x;
            if constexpr (pair) {
                v[i] += x.y;
                h[i] += w.y;
            }
        }
    }
    write14(first,u,g);
    if constexpr (pair) write14(second,v,h);
}

template<int warps, int resident, int steps, bool local, bool stage, int tiles>
static __global__ void __launch_bounds__(warps*32,resident) gate100(
        const void * up, const void * gate, const block_q8_1 * y, const int2 * plan,
        float * dst, int sy) {
    static_assert(sizeof(block_iq2_xs) == 74 && sizeof(block_q8_1) == 36);
    static_assert(QK_K == 256 && QK8_1 == 32 && 256 % (warps*tiles) == 0);
    constexpr int threads = warps*32;
    constexpr int words = 64*sizeof(block_q8_1)/sizeof(uint32_t);
    __shared__ uint32_t table[local ? 640 : 1];
    __shared__ uint32_t scratch[stage ? 2*words : 1];
    const int slot = blockIdx.y, tid = threadIdx.y*32 + threadIdx.x;
    ggml_cuda_pdl_sync();
    const int2 job = plan[slot];
    if (job.y == -2) return; // The previous occurrence writes this slot.
    const int row = 2*(blockIdx.x*warps*tiles + threadIdx.y);
    float * first = dst + slot*512 + row;
    if (job.x < 0) {
        if (threadIdx.x < 2) {
#pragma unroll
            for (int i = 0; i < tiles; ++i) first[i*2*warps + threadIdx.x] = 0.f;
        }
        return;
    }
    const int other = job.y < 0 ? slot : job.y;
    float * second = dst + other*512 + row;
    const auto * a = y + (slot/8)*sy;
    const auto * b = y + (other/8)*sy;
    if constexpr (local) {
#pragma unroll
        for (int k = tid; k < 640; k += threads)
            table[k] = k < 512 ? lut_iq2_xs[k] : flips7[k-512];
    }
    if constexpr (stage) {
#pragma unroll
        for (int k = tid; k < words; k += threads) {
            scratch[k] = reinterpret_cast<const uint32_t *>(a)[k];
            if (job.y >= 0) scratch[k+words] = reinterpret_cast<const uint32_t *>(b)[k];
        }
        a = reinterpret_cast<const block_q8_1 *>(scratch);
        b = reinterpret_cast<const block_q8_1 *>(scratch + words);
    }
    if constexpr (stage || local) __syncthreads();
#pragma unroll 1
    for (int i = 0; i < tiles; ++i) {
        const int offset = i*2*warps;
        const int base = job.x*4096 + (row + offset)*8;
        if (job.y < 0)
            swiglu100<false,local,steps>(up,gate,a,b,table,base,first+offset,second+offset);
        else
            swiglu100<true,local,steps>(up,gate,a,b,table,base,first+offset,second+offset);
    }
    ggml_cuda_pdl_lc();
}
