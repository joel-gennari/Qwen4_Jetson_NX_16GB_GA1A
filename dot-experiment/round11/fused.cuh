// IQ2_XXS, 2048 → 512, eight routes, one input channel, SwiGLU without bias.
// Two rows per warp. Each lane performs two successive 32-weight dot products.
template<bool local_tables>
__launch_bounds__(128, 1)
static __global__ void fused2048(
        const void * vx, const block_q8_1 * vy, const int32_t * ids, const void * gate,
        float * dst, uint32_t stride_row_x, uint32_t stride_col_y, uint32_t stride_col_dst,
        uint32_t stride_channel_x, uint32_t stride_channel_dst, uint32_t ids_stride) {
    static_assert(QK_K == 256 && QK8_1 == 32 && VDR_IQ2_XXS_Q8_1_MMVQ == 2);
    static_assert(ggml_cuda_get_physical_warp_size() == 32);
    const int lane = threadIdx.x, token = threadIdx.y;
    const int row0 = 2 * blockIdx.x, route = blockIdx.y;
    ggml_cuda_pdl_sync();

    __shared__ uint32_t table[local_tables ? 384 : 1];
    if constexpr (local_tables) {
        // Fill cooperatively, including skipped experts. No exits above the barrier.
        for (int i = token*32 + lane; i < 384; i += 32*blockDim.y) {
            table[i] = i < 256 ? lut_iq2_xxs[i] : flips7[i - 256];
        }
        __syncthreads();
    }

    const int32_t id = ids[route + token*ids_stride];
    float * out = dst + route*stride_channel_dst + token*stride_col_dst + row0;
    if (id < 0) {
        if (lane < 2) out[lane] = 0.f;
        return;
    }
    const uint32_t base = id*stride_channel_x + row0*stride_row_x;
    const block_q8_1 * y = vy + token*stride_col_y;
    const int kqs = 2*(lane & 7);
    float up[2] = {}, g[2] = {};
    // Leave the loop rolled to limit simultaneous live decoded weights.
#pragma unroll 1
    for (int step = 0; step < 2; ++step) {
        const int bx = (lane >> 3) + step*4;
#pragma unroll
        for (int i = 0; i < 2; ++i) {
            const int ib = base + i*stride_row_x + bx;
            if constexpr (local_tables) {
                up[i] += shared_iq2_xxs(vx, y+8*bx, ib, kqs, table);
                g[i] += shared_iq2_xxs(gate, y+8*bx, ib, kqs, table);
            } else {
                up[i] += select_iq2_xxs<true>(vx, y+8*bx, ib, kqs);
                g[i] += select_iq2_xxs<true>(gate, y+8*bx, ib, kqs);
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
