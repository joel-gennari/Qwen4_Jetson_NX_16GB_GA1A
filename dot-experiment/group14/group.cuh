// Pair occurrences in assignment order, keeping odd leftovers independent.
// A -1 partner denotes a single, -2 marks a follower whose leader writes both outputs.
static __global__ void plan14(const int32_t * ids, int stride, int2 * plan) {
    __shared__ int assigned[40];
    const int i = threadIdx.x;
    if (i < 40) assigned[i] = ids[(i/8)*stride+i%8];
    __syncthreads();
    if (i >= 40) return;
    const int id = assigned[i];
    int rank = 0, next = 40;
#pragma unroll
    for (int j = 0; j < 40; ++j) {
        const bool equal = id >= 0 && assigned[j] == id;
        rank += equal && j < i;
        if (equal && j > i && next == 40) next = j;
    }
    plan[i] = make_int2(id, (rank & 1) ? -2 : next == 40 ? -1 : next);
}

static __device__ __forceinline__ void write14(float * out, float * up, float * gate) {
    up[0] = warp_reduce_sum<32,true>(up[0]);
    gate[0] = warp_reduce_sum<32,true>(gate[0]);
    up[1] = warp_reduce_sum<32>(up[1]);
    gate[1] = warp_reduce_sum<32>(gate[1]);
    if (threadIdx.x == 0) out[0] = up[0]*ggml_cuda_op_silu_single(gate[0]);
    if (threadIdx.x == 1) out[1] = up[1]*ggml_cuda_op_silu_single(gate[1]);
}

template<int warps, int resident, int steps>
__launch_bounds__(warps*32,resident)
static __global__ void grouped14(const void * x, const block_q8_1 * y, const int2 * plan,
        const void * gate, float * dst, uint32_t stride_row_x, uint32_t stride_col_y,
        uint32_t stride_col_dst, uint32_t stride_channel_x, uint32_t stride_channel_dst) {
    static_assert(256 % warps == 0);
    const int lane = threadIdx.x, token = blockIdx.z, route = blockIdx.y;
    const int row0 = 2*(blockIdx.x*warps+threadIdx.y);
    ggml_cuda_pdl_sync();
    const int2 entry = plan[token*8+route];
    if (entry.y == -2) return; // block-uniform before the barrier
    float * out = dst + token*stride_col_dst + route*stride_channel_dst + row0;
    if (entry.x < 0) {
        if (lane < 2) out[lane] = 0.f;
        return;
    }
    __shared__ uint32_t table[384];
#pragma unroll
    for (int j = threadIdx.y*32 + lane; j < 384; j += warps*32)
        table[j] = j < 256 ? lut_iq2_xxs[j] : flips7[j-256];
    __syncthreads();
    const int kqs = 2*(lane & 7);
    const uint32_t base = entry.x*stride_channel_x + row0*stride_row_x;
    const auto * a = y + token*stride_col_y;
    float up[2] = {}, g[2] = {};
    if (entry.y < 0) {
#pragma unroll 2
        for (int step=0; step<2; ++step) {
            const int bx = (lane >> 3) + step*4;
#pragma unroll
            for (int i=0; i<2; ++i) {
                const int ib = base + i*stride_row_x + bx;
                up[i] += shared_iq2_xxs(x,a+8*bx,ib,kqs,table);
                g[i] += shared_iq2_xxs(gate,a+8*bx,ib,kqs,table);
            }
        }
        ggml_cuda_pdl_lc();
        write14(out,up,g);
        return;
    }
    const auto * b = y + (entry.y/8)*stride_col_y;
    float * second = dst + (entry.y/8)*stride_col_dst + (entry.y%8)*stride_channel_dst + row0;
    float up2[2] = {}, g2[2] = {};
#pragma unroll steps
    for (int step=0; step<2; ++step) {
        const int bx = (lane >> 3) + step*4;
#pragma unroll
        for (int i=0; i<2; ++i) {
            const int ib = base + i*stride_row_x + bx;
            const float2 v = pair_dot14(x,a+8*bx,b+8*bx,ib,kqs,table);
            const float2 w = pair_dot14(gate,a+8*bx,b+8*bx,ib,kqs,table);
            up[i] += v.x;
            up2[i] += v.y;
            g[i] += w.x;
            g2[i] += w.y;
        }
    }
    ggml_cuda_pdl_lc();
    write14(out,up,g);
    write14(second,up2,g2);
}
