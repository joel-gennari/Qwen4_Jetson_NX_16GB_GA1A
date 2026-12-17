// Share the decoded 32-value vector while preserving the Q8_1 sum correction.
template<ggml_type type, bool second, bool local>
static __device__ __forceinline__ float2 decode122(const void * x, const block_q8_1 * a,
        const block_q8_1 * b, int ib, int q, const uint32_t * table) {
    static_assert(type == GGML_TYPE_IQ1_S && sizeof(block_iq1_s) == 50);
    const auto & w = static_cast<const block_iq1_s *>(x)[ib];
    const uint32_t packed = get_int_b2(w.qs,q);
    const int bits = w.qh[q];
    int s=0,t=0;
#pragma unroll
    for (int i=0;i<4;++i) {
        const unsigned code = ((packed >> (8*i)) & 255) | (((bits >> (3*i)) & 7) << 8);
        const unsigned grid = local ? table[code] : iq1s_grid_gpu[code];
        const int v = grid & 0x0f0f0f0f, u = (grid>>4) & 0x0f0f0f0f;
        s = ggml_cuda_dp4a(v,get_int_b4(a[q].qs,2*i),s);
        s = ggml_cuda_dp4a(u,get_int_b4(a[q].qs,2*i+1),s);
        if constexpr (second) {
            t = ggml_cuda_dp4a(v,get_int_b4(b[q].qs,2*i),t);
            t = ggml_cuda_dp4a(u,get_int_b4(b[q].qs,2*i+1),t);
        }
    }
    const float d = __half2float(w.d)*(((bits>>11)&14)+1);
    const float offset = -1.f+IQ1S_DELTA-(bits&0x8000)*(2.f*IQ1S_DELTA/0x8000);
    const float2 ds = __half22float2(a[q].ds);
    float other=0.f;
    if constexpr (second) {
        const float2 dt = __half22float2(b[q].ds);
        other = d*(dt.x*t+dt.y*offset);
    }
    return make_float2(d*(ds.x*s+ds.y*offset),other);
}
