// A block covers sixteen adjacent rows of one routed expert for one token.
// Mode 1 keeps T7 arithmetic. Modes 2 and 3 stage signs, then magnitudes too.
template<ggml_type type, int mode>
__launch_bounds__(256, 1)
static __global__ void grouped_down(
        const void * vx, const void * vy, const int32_t * ids, float * dst,
        uint32_t stride_row_x, uint32_t stride_col_y, uint32_t stride_col_dst,
        uint32_t stride_channel_x, uint32_t stride_channel_y, uint32_t stride_channel_dst,
        uint32_t ids_stride) {
    static_assert(type == GGML_TYPE_IQ2_XS || type == GGML_TYPE_IQ2_S);
    static_assert(mode >= 1 && mode <= 3);
    static_assert(QK_K == 256 && QK8_1 == 32 && VDR_IQ2_XS_Q8_1_MMVQ == 2 && VDR_IQ2_S_Q8_1_MMVQ == 2);
    constexpr bool xs = type == GGML_TYPE_IQ2_XS;
    constexpr int signs = xs ? 128 : 256;
    constexpr int words = mode == 3 ? signs * 5 : signs;
    const uint32_t side = threadIdx.x >> 4;
    const uint32_t lane = threadIdx.x & 15;
    const uint32_t row = 16 * blockIdx.x + 2 * threadIdx.y + side;
    const uint32_t token = blockIdx.z;
    const uint32_t route = blockIdx.y;
    ggml_cuda_pdl_sync();
    const int32_t id = ids[route + token * ids_stride];
    __shared__ uint32_t table[mode == 1 ? 1 : words];
    if constexpr (mode != 1) {
#pragma unroll
        for (int i = 32*threadIdx.y + threadIdx.x; i < words; i += 256) {
            if constexpr (xs) {
                table[i] = i < signs ? flips7[i] : lut_iq2_xs[i - signs];
            } else {
                table[i] = i < signs ? flips8[i] : lut_iq2_s[i - signs];
            }
        }
        __syncthreads();
    }
    float sum = 0.0f;
    if (id >= 0) {
        const uint32_t bx = lane >> 3;
        const auto * y = (const block_q8_1 *) vy + route*stride_channel_y + token*stride_col_y + bx*8;
        const int ib = id*stride_channel_x + row*stride_row_x + bx;
        const int offset = 2*(lane & 7);
        if constexpr (mode == 1) {
            constexpr auto dot = xs ? select_iq2_xs<false> : select_iq2_s<false>;
            sum += dot(vx, y, ib, offset);
        } else {
            constexpr auto dot = xs ? staged_iq2_xs<mode == 3> : staged_iq2_s<mode == 3>;
            sum += dot(vx, y, ib, offset, table);
        }
    }
    ggml_cuda_pdl_lc();
    sum = warp_reduce_sum<16>(sum + 0.0f);
    if (lane == side) dst[route*stride_channel_dst + token*stride_col_dst + row] = sum;
}
