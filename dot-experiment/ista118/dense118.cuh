// Five-position IQ4_XS. Reuse Q8_1 inputs across neighbouring output
// rows within each warp. Split each row at the same two native K ranges.
template<int K, int warps, int resident, int tile, bool stage>
static __global__ void __launch_bounds__(32*warps, resident) dense118(
        const block_iq4_xs * __restrict__ x, const block_q8_1 * __restrict__ y,
        float * __restrict__ dst, int sx, int sy, int sd) {
    static_assert(K == 2048 || K == 4096);
    static_assert(sizeof(block_iq4_xs) == 136 && sizeof(block_q8_1) == 36);
    static_assert(tile == 2 || tile == 4);
    const int lane = threadIdx.x, sub = lane & 7;
    const int first = (blockIdx.x*warps + threadIdx.y)*tile;
    constexpr int words = 9*K/32;
    ggml_cuda_pdl_sync();
    __shared__ uint32_t ys[stage ? 5*words : 1];
    if constexpr (stage) {
        for (int i=32*threadIdx.y+lane; i<5*words; i+=32*warps)
            ys[i] = reinterpret_cast<const uint32_t *>(y+(i/words)*sy)[i%words];
        __syncthreads();
    }
    float value[tile][5] = {};
#pragma unroll 1
    for (int halfrow=0; halfrow<2; ++halfrow) {
        float local[tile][5] = {};
#pragma unroll
        for (int base=0; base<K/256; base+=8) {
            const int k = base + halfrow*4 + (lane>>3);
            int2 v[tile][4];
            int scale[tile];
            float d[tile];
#pragma unroll
            for (int row=0; row<tile; ++row) {
                const auto &w = x[(first+row)*sx+k];
                const int lo = (w.scales_l[sub>>1] >> (4*(sub&1))) & 15;
                scale[row] = lo + 16*((w.scales_h >> (2*sub)) & 3) - 32;
                d[row] = __half2float(w.d);
#pragma unroll
                for (int j=0; j<2; ++j) {
                    const int2 both = reinterpret_cast<const int2 *>(w.qs)[2*sub+j];
                    v[row][2*j] = get_int_from_table_16(both.x,kvalues_iq4nl);
                    v[row][2*j+1] = get_int_from_table_16(both.y,kvalues_iq4nl);
                }
            }
#pragma unroll
            for (int j=0; j<5; ++j) {
                const auto * vec = stage ? reinterpret_cast<const block_q8_1 *>(ys)+j*(K/32) : y+j*sy;
                const auto &a = vec[k*8+sub];
                int sum[tile] = {};
#pragma unroll
                for (int i=0; i<4; ++i) {
                    const int l = get_int_b4(a.qs,i);
                    const int h = get_int_b4(a.qs,i+4);
#pragma unroll
                    for (int r=0; r<tile; ++r) {
                        sum[r] = ggml_cuda_dp4a(v[r][i].x,l,sum[r]);
                        sum[r] = ggml_cuda_dp4a(v[r][i].y,h,sum[r]);
                    }
                }
#pragma unroll
                for (int r=0; r<tile; ++r)
                    local[r][j] += (d[r]*__low2float(a.ds))*float(sum[r]*scale[r]);
            }
        }
#pragma unroll
        for (int i=0; i<tile; ++i) {
#pragma unroll
            for (int j=0; j<5; ++j) value[i][j] += local[i][j];
        }
    }
#pragma unroll
    for (int i=0; i<tile; ++i) {
#pragma unroll
        for (int j=0; j<5; ++j) {
            const float s = (i&1) ? warp_reduce_sum<32>(value[i][j]) : warp_reduce_sum<32,true>(value[i][j]);
            if (lane == (i&1)) dst[j*sd+first+i] = s;
        }
    }
    ggml_cuda_pdl_lc();
}
