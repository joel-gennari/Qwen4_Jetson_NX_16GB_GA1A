// IQ1_M gate/up only, eight routes and one Q8_1 input per token.
template<int warps, int steps, int mode>
__launch_bounds__(warps*32,1)
static __global__ void iq1_gate(
        const void * vx, const block_q8_1 * vy, const int32_t * ids, const void * gate,
        float * dst, uint32_t stride_row_x, uint32_t stride_col_y, uint32_t stride_col_dst,
        uint32_t stride_channel_x, uint32_t stride_channel_dst, uint32_t ids_stride) {
    static_assert(GGML_TYPE_IQ1_M == 29 && sizeof(block_iq1_m) == 56);
    static_assert(QK_K == 256 && QK8_1 == 32 && QI1_M == 8 && VDR_IQ1_M_Q8_1_MMVQ == 1);
    static_assert(256 % warps == 0);
    const int lane = threadIdx.x, token = blockIdx.z, route = blockIdx.y;
    const int row = 2*(warps*blockIdx.x + threadIdx.y);
    ggml_cuda_pdl_sync();
    __shared__ uint32_t local_grid[mode == 2 ? 2048 : 1];
    if constexpr (mode == 2) {
#pragma unroll
        for (int i=32*threadIdx.y+lane; i<2048; i+=32*warps)
            local_grid[i] = iq1_selectors[i];
        __syncthreads();
    }
    const auto * table = mode == 2 ? local_grid : iq1_selectors;
    const int id = ids[route+token*ids_stride];
    float * out = dst + route*stride_channel_dst + token*stride_col_dst + row;
    if (id < 0) {
        if (lane < 2) out[lane] = 0.f;
        return;
    }
    const int base = id*stride_channel_x + row*stride_row_x;
    const auto * y = vy + token*stride_col_y;
    float up[2] = {}, g[2] = {};
#pragma unroll steps
    for (int step=0; step<2; ++step) {
        const int bx = (lane >> 3) + step*4;
#pragma unroll
        for (int i=0; i<2; ++i) {
            const int ib = base + i*stride_row_x + bx;
            if constexpr (mode == 0) {
                up[i] += vec_dot_iq1_m_q8_1(vx, y+8*bx, ib, lane&7);
                g[i] += vec_dot_iq1_m_q8_1(gate, y+8*bx, ib, lane&7);
            } else {
                up[i] += selector_iq1_m(vx, y+8*bx, ib, lane&7, table);
                g[i] += selector_iq1_m(gate, y+8*bx, ib, lane&7, table);
            }
        }
    }
    ggml_cuda_pdl_lc();
    up[0] = warp_reduce_sum<32, true>(up[0]);
    g[0] = warp_reduce_sum<32, true>(g[0]);
    up[1] = warp_reduce_sum<32>(up[1]);
    g[1] = warp_reduce_sum<32>(g[1]);
    if (lane == 0) out[0] = up[0]*ggml_cuda_op_silu_single(g[0]);
    if (lane == 1) out[1] = up[1]*ggml_cuda_op_silu_single(g[1]);
}
