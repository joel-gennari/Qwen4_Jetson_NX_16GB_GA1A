// Q8_0 HC at 8192 x 260. Keep the pinned MMA instructions, K traversal
// and four warp reduction. Pipelining only changes how weights arrive.
template<int stages, bool coop, bool pad, bool trim, int unroll>
static __global__ void __launch_bounds__(128, 2) hc70(
        const char *x, const int4 *y, float *dst, int cols, int stride) {
#if defined(CP_ASYNC_AVAILABLE)
    static_assert(sizeof(block_q8_0)==34 && MMQ_FEW_NWARPS==4 && MMQ_FEW_NROWS==16);
    static_assert(!pad || coop);
    extern __shared__ char sm70[];
    const int lane=threadIdx.x, w=threadIdx.y, row0=16*blockIdx.x;
    constexpr int units=coop ? 2 : 1, iterations=8/units;
    constexpr int pitch=units*272+16*pad, chunk=16*pitch, stage=4*chunk;
    const int last = trim && row0==256 ? 4 : 16;
    const unsigned base=ggml_cuda_cvta_generic_to_shared(sm70);
    auto copy = [&](int i) {
        const unsigned offset=base+(i%stages)*stage;
        if constexpr (coop) {
            // The first 128 contiguous chunks of one row back all four
            // warps. Distribute the remaining eight chunks across lanes.
#pragma unroll
            for (int r=0;r<16;++r) {
                if (r < last) {
                    const char *from=x+min(row0+r,259)*8704+i*2176;
                    const int t=32*w+lane;
                    cp_async_cg_16<0>(offset+(t/34)*chunk+r*pitch+16*(t%34),from+16*t);
                }
            }
            const int r=4*w+lane/8;
            if (r < last)
                cp_async_cg_16<0>(offset+3*chunk+r*pitch+16*(26+lane%8),
                    x+min(row0+r,259)*8704+i*2176+16*(128+lane%8));
        } else {
            const int unit=2*w+8*(i/2)+i%2;
#pragma unroll
            for (int j=0; j<9; ++j) {
                const int t=lane+32*j;
                if (t<last*17)
                    cp_async_cg_16<0>(offset+w*chunk+16*t,
                        x+min(row0+t/17,259)*8704+unit*pitch+16*(t%17));
            }
        }
    };
#pragma unroll
    for (int i=0;i<stages-1;++i) {
        copy(i);
        cp_async_commit_group();
    }
    ggml_cuda_pdl_sync();
    mmq_few_y_frag yf[1];
    mmq_few_load_y(yf[0],y+2*w*MMQ_FEW_Q8_1_INT4);
    float sum[1][4]={};
#pragma unroll unroll
    for (int i=0; i<iterations; ++i) {
        if (i+stages-1<iterations) copy(i+stages-1);
        cp_async_commit_group();
        cp_async_wait_group<stages-1>();
        if constexpr (coop) __syncthreads(); else ggml_cuda_syncwarp();
#pragma unroll
        for (int u=0;u<units;++u) {
            const int r=lane/4;
            const char *from=sm70+(i%stages)*stage+w*chunk+u*272;
            const char *const xr[2]={from+(r&(last-1))*pitch, from+((r+8)&(last-1))*pitch};
            mmq_few_vec_dot_q8_0_iq4_nl<GGML_TYPE_Q8_0,1>(xr,yf,sum);
            const int j=units*i+u+1;
            if (j<8) mmq_few_load_y(yf[0],y+(2*w+8*(j/2)+j%2)*MMQ_FEW_Q8_1_INT4);
        }
        if constexpr (coop) __syncthreads(); else ggml_cuda_syncwarp();
    }
    cp_async_wait_all();
    ggml_cuda_pdl_lc();
    __syncthreads();
    float *scratch=(float *)sm70;
    if (w) {
#pragma unroll
        for (int l=0;l<4;l++) scratch[((w-1)*4+l)*32+lane]=sum[0][l];
    }
    __syncthreads();
    if (w) return;
#pragma unroll
    for (int i=0;i<3;i++) {
#pragma unroll
        for (int l=0;l<4;l++) sum[0][l]+=scratch[(i*4+l)*32+lane];
    }
#pragma unroll
    for (int l=0;l<4;l++) {
        const int r=row0+tile<16,8,int>::get_i(l), c=tile<16,8,int>::get_j(l);
        if (r<260 && c<cols) dst[c*stride+r]=sum[0][l];
    }
#else
    GGML_UNUSED_VARS(x,y,dst,cols,stride);
    NO_DEVICE_CODE;
#endif
}
