// One warp per token and two rows. The original 32-lane kernel on a
// 512-element row uses lanes 0..15 and reduces against 16 zero lanes.
#define IQ2_HALF_WARP
template<ggml_type type>
__launch_bounds__(MMVQ_MAX_BATCH_SIZE*32, 1)
static __global__ void iq2_down(
        const void * vx, const void * vy, const int32_t * ids, float * dst,
        uint32_t stride_row_x, uint32_t stride_col_y, uint32_t stride_col_dst,
        uint32_t stride_channel_x, uint32_t stride_channel_y, uint32_t stride_channel_dst,
        uint32_t ids_stride) {
    static_assert(ggml_cuda_type_traits<type>::qi == 16 && ggml_cuda_type_traits<type>::qk == 256);
    static_assert(VDR_IQ2_XXS_Q8_1_MMVQ == 2 && VDR_IQ2_XS_Q8_1_MMVQ == 2);
    constexpr auto dot = type == GGML_TYPE_IQ2_XXS ? packed_iq2_xxs : packed_iq2_xs;
    const uint32_t side = threadIdx.x >> 4;
    const uint32_t lane = threadIdx.x & 15;
    const uint32_t row = 2 * blockIdx.x + side;
    const uint32_t token = threadIdx.y;
    const uint32_t route = blockIdx.y;
    ggml_cuda_pdl_sync();
    const int32_t id = ids[route + token * ids_stride];
    float sum = 0.0f;
    if (id >= 0) {
        const auto * y = (const block_q8_1 *) vy + route*stride_channel_y + token*stride_col_y;
        const uint32_t bx = lane >> 3;
        sum += dot(vx, y + bx*8, id*stride_channel_x + row*stride_row_x + bx, 2*(lane & 7));
    }
    ggml_cuda_pdl_lc();
    // Same first addition as XOR-16 against zero, then offsets 8,4,2,1.
    // Preserve the original writer's lane within each row (0, then 1).
    sum = warp_reduce_sum<16>(sum + 0.0f);
    if (lane == side) dst[route*stride_channel_dst + token*stride_col_dst + row] = sum;
}
