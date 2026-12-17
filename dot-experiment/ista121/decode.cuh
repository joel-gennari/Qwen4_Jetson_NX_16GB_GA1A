// Four seven-bit sign selectors and one scale per 32 coefficients.
// Keep the signed integer rounding in exactly the same order as MMVQ.
template<ggml_type type, bool second, bool local>
static __device__ __forceinline__ float2 decode121(const void * x, const block_q8_1 * a,
        const block_q8_1 * b, int ib, int q, const uint32_t * table) {
    static_assert(type == GGML_TYPE_IQ3_XXS && sizeof(block_iq3_xxs) == 98);
    const auto & w = static_cast<const block_iq3_xxs *>(x)[ib];
    const uint32_t meta = get_int_b2(w.qs,16+q);
    const uint32_t lo = get_int_b2(w.qs,2*q), hi = get_int_b2(w.qs,2*q+1);
    int s=0, t=0;
#pragma unroll
    for (int j=0; j<4; ++j) {
        const uint32_t packed = (j<2 ? lo : hi) >> (16*(j&1));
        const unsigned signs = unpack_ksigns(meta >> (7*j)) & 255;
#pragma unroll
        for (int half=0; half<2; ++half) {
            const unsigned code = (packed >> (8*half)) & 255;
            const unsigned mag = (local ? table : iq3xxs_grid)[code];
            const unsigned spread = ((signs >> (4*half)) & 15) * 0x10204080u;
            unsigned mask;
            asm("prmt.b32 %0, %1, 0, 0xba98;" : "=r"(mask) : "r"(spread));
            const int v = (mag ^ mask) + (mask & 0x01010101u);
            s = ggml_cuda_dp4a(v,get_int_b4(a[q].qs,2*j+half),s);
            if constexpr (second) t = ggml_cuda_dp4a(v,get_int_b4(b[q].qs,2*j+half),t);
        }
    }
    const float d = __half2float(w.d);
    const int ls = meta >> 28;
    float other=0.f;
    if constexpr (second) other = (d*__low2float(b[q].ds))*((ls*t+t/2)/2);
    return make_float2((d*__low2float(a[q].ds))*((ls*s+s/2)/2),other);
}
