// Fixed 256 -> 8192, five-position dense Q8_0 MMVQ on SM87. All strides
// are in their respective block types, except sd which counts float elements.
template<int warps, int resident, int tile, bool aligned, bool stage>
static __global__ void __launch_bounds__(32*warps,resident) dense106(
        const block_q8_0 * __restrict__ x, const block_q8_1 * __restrict__ y,
        float * __restrict__ dst, int sx, int sy, int sd) {
    static_assert(QK8_0 == 32 && QK8_1 == 32 && sizeof(block_q8_0) == 34 && sizeof(block_q8_1) == 36);
    static_assert(8192 % (warps*tile) == 0);
    const int lane = threadIdx.x, warp = threadIdx.y;
    const int row0 = (blockIdx.x*warps + warp)*tile;
    const int block = lane >> 2, word = 2*(lane & 3);
    ggml_cuda_pdl_sync();

    // Each warp reuses the same ten activation words and five scales per
    // lane. Optional staging reads each of the five 8-block vectors once.
    __shared__ uint32_t scratch[stage ? 360 : 1];
    if constexpr (stage) {
#pragma unroll
        for (int i = warp*32 + lane; i < 360; i += 32*warps) {
            scratch[i] = reinterpret_cast<const uint32_t *>(y + (i/72)*sy)[i%72];
        }
        __syncthreads();
    }
    int u[5][2];
    float scale[5];
#pragma unroll
    for (int j = 0; j < 5; ++j) {
        const block_q8_1 * a = stage ? reinterpret_cast<const block_q8_1 *>(scratch) + j*8 : y + j*sy;
        scale[j] = __low2float(a[block].ds);
        u[j][0] = get_int_b4(a[block].qs,word);
        u[j][1] = get_int_b4(a[block].qs,word+1);
    }
#pragma unroll
    for (int i = 0; i < tile; ++i) {
        const int row = row0+i;
        const int ib = row*sx+block;
        const float d = __half2float(x[ib].d);
        int v0, v1;
        if constexpr (aligned) {
            // Two consecutive 34-byte blocks occupy 17 aligned words.
            // Even blocks have a half-word prefix. Odd payloads are aligned.
            const auto * p = reinterpret_cast<const uint32_t *>(x + (ib & ~1)) + 8*(ib & 1) + word;
            const int shift = 16*(1 + (ib & 1));
            v0 = __funnelshift_rc(p[0],p[1],shift);
            v1 = __funnelshift_rc(p[1],p[2],shift);
        } else {
            v0 = get_int_b2(x[ib].qs,word);
            v1 = get_int_b2(x[ib].qs,word+1);
        }
#pragma unroll
        for (int j = 0; j < 5; ++j) {
            int sum = ggml_cuda_dp4a(v0,u[j][0],0);
            sum = ggml_cuda_dp4a(v1,u[j][1],sum);
            // The stock second warp contributes +0. Preserve zero signs,
            // the two native reductions and the lane that owns each result.
            float value = __fadd_rn((d*scale[j])*float(sum),0.f);
            value = (row & 1) ? warp_reduce_sum<32>(value) : warp_reduce_sum<32,true>(value);
            if (lane == (row & 1)) dst[j*sd+row] = value;
        }
    }
    ggml_cuda_pdl_lc();
}
