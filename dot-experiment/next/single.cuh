// SM87 Q4_K, K=2048, 16 rows/block and 1..8 columns. Caller checks contiguous,
// 16-byte aligned weights, unbatched input, no IDs, one unit group per warp.
template<int mode>
__launch_bounds__(128, 2)
static __global__ void single2048(const char * x, const int4 * y, float * dst, int ncols, int stride) {
#if defined(CP_ASYNC_AVAILABLE)
    static_assert(sizeof(block_q4_K)==144 && MMQ_FEW_NWARPS==4);
    extern __shared__ char s2048[];
    const int lane=threadIdx.x, w=threadIdx.y;
    const int row=16*blockIdx.x;
    const char * src=x+row*1152;
    constexpr int pitch=mode==0 ? 288 : mode==1 ? 304 : mode==2 ? 1152 : mode==3 ? 1168 : 1184;
    constexpr bool direct=mode==5;
    if constexpr (!direct) {
        unsigned off=ggml_cuda_cvta_generic_to_shared(s2048);
#pragma unroll
        for(int step=0;step<9;step++) {
            if constexpr(mode<2) {
                const int idx=lane+32*step;
                const int r=idx/18, byte=(idx%18)*16;
                cp_async_cg_16<0>(off+(16*w+r)*pitch+byte,src+r*1152+w*288+byte);
            } else {
                const int idx=lane+32*w+128*step;
                const int r=idx/72, byte=(idx%72)*16;
                cp_async_cg_16<0>(off+r*pitch+byte,src+idx*16);
            }
        }
        cp_async_commit_group();
    }
    ggml_cuda_pdl_sync();
    mmq_few_y_frag yf[2][1];
#pragma unroll
    for(int k=0;k<2;k++) mmq_few_load_y(yf[k][0],y+(2*w+k)*MMQ_FEW_Q8_1_INT4);
    if constexpr(!direct) {
        cp_async_wait_all();
        if constexpr(mode<2) ggml_cuda_syncwarp(); else __syncthreads();
    }
    float sum[1][4]={};
#pragma unroll
    for(int k=0;k<2;k++) {
        const char * from = direct ? src+288*w : mode<2 ? s2048+16*w*pitch : s2048+288*w;
        constexpr int p=direct ? 1152 : pitch;
        const char * const xr[2]={from+lane/4*p+k*144, from+(lane/4+8)*p+k*144};
        mmq_few_vec_dot_q45_K<GGML_TYPE_Q4_K,1>(xr,yf[k],sum);
    }
    ggml_cuda_pdl_lc();
    float * scratch=(float *)s2048;
    if constexpr(!direct) __syncthreads();
    if (w) {
#pragma unroll
        for(int l=0;l<4;l++) scratch[((w-1)*4+l)*32+lane]=sum[0][l];
    }
    __syncthreads();
    if(w) return;
#pragma unroll
    for(int i=0;i<3;i++) {
#pragma unroll
        for(int l=0;l<4;l++) sum[0][l]+=scratch[(i*4+l)*32+lane];
    }
#pragma unroll
    for(int l=0;l<4;l++) {
        const int j=tile<16,8,int>::get_j(l);
        if (j<ncols) dst[j*stride+row+tile<16,8,int>::get_i(l)]=sum[0][l];
    }
#else
    GGML_UNUSED_VARS(x,y,dst,ncols,stride);
    NO_DEVICE_CODE;
#endif
}
