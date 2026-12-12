// SM87 HC projections only. Each warp visits its original four pairs of
// 256-element units. Each stage holds one unit per row instead of two.
__launch_bounds__(128, 2)
static __global__ void hc8192(const char *x, const int4 *y, float *dst, int cols, int stride) {
#if defined(CP_ASYNC_AVAILABLE)
    static_assert(sizeof(block_q8_0)==34 && MMQ_FEW_NWARPS==4 && MMQ_FEW_NROWS==16);
    extern __shared__ char hc_smem[];
    const int lane=threadIdx.x, w=threadIdx.y, row0=16*blockIdx.x;
    constexpr int pitch=272, stage=16*pitch;
    char *ring=hc_smem+2*w*stage;
    const unsigned base=ggml_cuda_cvta_generic_to_shared(ring);
    auto copy = [&](int slot, int unit) {
#pragma unroll
        for (int j=0; j<9; ++j) {
            const int chunk=lane+32*j;
            if (chunk<16*17) {
                const int row=min(row0+chunk/17,259);
                cp_async_cg_16<0>(base+slot*stage+16*chunk,
                                  x+row*8704+unit*pitch+16*(chunk%17));
            }
        }
    };
    copy(0,2*w);
    cp_async_commit_group();
    ggml_cuda_pdl_sync();
    mmq_few_y_frag yf[1];
    mmq_few_load_y(yf[0], y+(2*w)*MMQ_FEW_Q8_1_INT4);
    float sum[1][4]={};
#pragma unroll 1
    for (int i=0; i<8; ++i) {
        const int next=2*w+8*((i+1)/2)+(i+1)%2;
        if (i<7) copy((i+1)%2,next);
        cp_async_commit_group();
        cp_async_wait_group<1>();
        ggml_cuda_syncwarp();
        const char *from=ring+(i%2)*stage+(lane/4)*pitch;
        const char *const xr[2]={from,from+8*pitch};
        mmq_few_vec_dot_q8_0_iq4_nl<GGML_TYPE_Q8_0,1>(xr,yf,sum);
        if (i<7) mmq_few_load_y(yf[0],y+next*MMQ_FEW_Q8_1_INT4);
        ggml_cuda_syncwarp();
    }
    cp_async_wait_all();
    ggml_cuda_pdl_lc();
    // Reuse the tile only after all four warps have finished reading it.
    __syncthreads();
    float *scratch=(float *)hc_smem;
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
