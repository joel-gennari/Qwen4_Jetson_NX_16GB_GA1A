// Each lane owns a 32-coefficient group. Keep both activation accumulators
// independent when a second token selected the same expert.
template<ggml_type type, bool second, bool local>
static __device__ __forceinline__ float2 decode98(const void * x, const block_q8_1 * a,
        const block_q8_1 * b, int ib, int q, const uint32_t * table) {
    static_assert(type == GGML_TYPE_IQ3_S && sizeof(block_iq3_s) == 110);
    const auto & w = static_cast<const block_iq3_s *>(x)[ib];
    const uint32_t lo = get_int_b2(w.qs, 2*q);
    const uint32_t hi = get_int_b2(w.qs, 2*q+1);
    const uint32_t msb = w.qh[q];
    const uint32_t signs = get_int_b2(w.signs, q);
    const int scale = 1 + 2*((w.scales[q/2] >> (4*(q&1))) & 15);
    int s=0, t=0;
#pragma unroll
    for (int i=0; i<8; ++i) {
        const unsigned code = (((i<4 ? lo : hi) >> (8*(i&3))) & 255) | (((msb >> i)&1)<<8);
        const unsigned mag = (local ? table : iq3s_grid)[code];
        // Scatter a sign nibble to the high bit of each byte, then sign
        // extend each byte via PRMT. Nonzero magnitudes prevent byte carry.
        const unsigned spread = ((signs >> (4*i)) & 15) * 0x10204080u;
        unsigned mask;
        asm("prmt.b32 %0, %1, 0, 0xba98;" : "=r"(mask) : "r"(spread));
        const int v = (mag ^ mask) + (mask & 0x01010101u);
        s = ggml_cuda_dp4a(v, get_int_b4(a[q].qs,i), s);
        if constexpr (second) t = ggml_cuda_dp4a(v, get_int_b4(b[q].qs,i), t);
    }
    const float d = __half2float(w.d);
    float other = 0.f;
    if constexpr (second) other = (d*__low2float(b[q].ds))*(scale*t);
    return make_float2((d*__low2float(a[q].ds))*(scale*s), other);
}
