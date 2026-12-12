// Forty strided assignments become forty descriptors, one per original slot.
// -1 gives zero output, -2 leaves both stores to the preceding matching slot.
static __global__ void pair_routes(const int32_t * ids, int stride, int2 * plan) {
    __shared__ int id[40];
    const int i = threadIdx.x;
    ggml_cuda_pdl_sync();
    if (i < 40) id[i] = ids[(i>>3)*stride + (i&7)];
    __syncthreads();
    if (i >= 40) return;
    const int expert = id[i];
    int rank = 0, next = -1;
#pragma unroll
    for (int j=39; j>=0; --j) {
        if (id[j] == expert) {
            if (j < i) ++rank;
            if (j > i) next = j;
        }
    }
    plan[i] = expert < 0 ? make_int2(-1,-1) :
              (rank & 1) ? make_int2(-2,-1) : make_int2(expert,next);
}

template<ggml_type type, int warps>
__launch_bounds__(32*(warps ? warps : 5),1)
static __global__ void reuse_down(
        const void * vx, const block_q8_1 * vy, const int32_t * ids, const int2 * plan,
        float * dst, uint32_t stride_row_x, uint32_t stride_col_y, uint32_t stride_col_dst,
        uint32_t stride_channel_x, uint32_t stride_channel_y, uint32_t stride_channel_dst,
        uint32_t ids_stride) {
    static_assert(type == GGML_TYPE_IQ2_XS || type == GGML_TYPE_IQ2_S);
    static_assert(QK_K == 256 && QK8_1 == 32 && VDR_IQ2_XS_Q8_1_MMVQ == 2 && VDR_IQ2_S_Q8_1_MMVQ == 2);
    constexpr bool xs = type == GGML_TYPE_IQ2_XS;
    const uint32_t side = threadIdx.x >> 4, lane = threadIdx.x & 15, bx = lane >> 3;
    const uint32_t row = 2*(warps ? blockIdx.x*warps+threadIdx.y : blockIdx.x) + side;
    const uint32_t route = blockIdx.y & 7, token = warps ? blockIdx.y >> 3 : threadIdx.y;
    ggml_cuda_pdl_sync();
    const int2 job = warps ? plan[blockIdx.y] : make_int2(ids[route+token*ids_stride],-1);
    if (warps && job.x == -2) return;
    const auto * y = vy + token*stride_col_y + route*stride_channel_y + bx*8;
    const int ib = job.x*stride_channel_x + row*stride_row_x + bx;
    const int iqs = 2*(lane&7);
    float sum = 0.f;
    if (warps && job.y >= 0) {
        const uint32_t t = job.y >> 3, r = job.y & 7;
        const auto * y2 = vy + t*stride_col_y + r*stride_channel_y + bx*8;
        constexpr auto two = xs ? paired_iq2_xs<true> : paired_iq2_s<true>;
        const float2 pair = two(vx,y,ib,iqs,y2);
        sum += pair.x;
        const float other = warp_reduce_sum<16>((0.f + pair.y) + 0.f);
        if (lane == side) dst[t*stride_col_dst + r*stride_channel_dst + row] = other;
    } else if (job.x >= 0) {
        constexpr auto one = xs ? paired_iq2_xs<false> : paired_iq2_s<false>;
        sum += one(vx,y,ib,iqs,nullptr).x;
    }
    ggml_cuda_pdl_lc();
    sum = warp_reduce_sum<16>(sum + 0.f);
    if (lane == side) dst[token*stride_col_dst + route*stride_channel_dst + row] = sum;
}
