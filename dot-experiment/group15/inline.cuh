// Each warp reads the same route and votes on all 40 candidate slots.
// The 64-bit mask works even for a repeated expert within a single token.
static __device__ __forceinline__ int2 vote15(const int32_t * ids, int stride, int token, int route) {
    const int lane = threadIdx.x, i = token*8 + route;
    const int id = ids[token*stride + route];
    const int a = ids[(lane/8)*stride + lane%8];
    const int b = ids[4*stride + lane%8];
    const uint32_t lo = __ballot_sync(0xffffffffu, a == id);
    const uint32_t hi = __ballot_sync(0xffffffffu, b == id) & 255;
    const uint64_t mask = lo | (uint64_t(hi)<<32);
    const int rank = __popcll(mask & ((1ull<<i)-1));
    const int next = __ffsll(mask & (~0ull<<(i+1))) - 1;
    return make_int2(id, id < 0 ? -1 : (rank&1) ? -2 : next);
}
