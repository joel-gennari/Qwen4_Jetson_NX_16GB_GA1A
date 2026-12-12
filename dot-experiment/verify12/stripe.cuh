// Preserve the T5 arithmetic and output layout. Eight neighboring lanes stage
// one 128-byte stripe of the same row. Each row is exactly nine stripes wide.
template<int pitch, int blocks>
__launch_bounds__(128, blocks)
static __global__ void stripe2048(const char * x, const int4 * y, float * dst, int ncols, int stride) {
#if defined(CP_ASYNC_AVAILABLE)
    static_assert(sizeof(block_q4_K)==144 && MMQ_FEW_NWARPS==4);
    static_assert(pitch >= 1152 && pitch % 16 == 0);
    extern __shared__ char stripe_smem[];
    const int lane = threadIdx.x, w = threadIdx.y;
    const int row = 16*blockIdx.x;
    const int r = 4*w + lane/8;
    const int byte = 16*(lane%8);
    const char * src = x + (row+r)*1152 + byte;
    unsigned off = ggml_cuda_cvta_generic_to_shared(stripe_smem) + r*pitch + byte;
#pragma unroll
    for (int step=0; step<9; step++)
        cp_async_cg_16<0>(off + 128*step, src + 128*step);
    cp_async_commit_group();
    ggml_cuda_pdl_sync();
    mmq_few_y_frag yf[2][1];
#pragma unroll
    for (int k=0; k<2; k++) mmq_few_load_y(yf[k][0], y+(2*w+k)*MMQ_FEW_Q8_1_INT4);
    cp_async_wait_all();
    __syncthreads();
    float sum[1][4]={};
#pragma unroll
    for (int k=0; k<2; k++) {
        const char * from = stripe_smem + 288*w + lane/4*pitch + k*144;
        const char * const xr[2] = {from, from+8*pitch};
        mmq_few_vec_dot_q45_K<GGML_TYPE_Q4_K,1>(xr, yf[k], sum);
    }
    ggml_cuda_pdl_lc();
    float * scratch = (float *)stripe_smem;
    __syncthreads();
    if (w) {
#pragma unroll
        for (int l=0; l<4; l++) scratch[((w-1)*4+l)*32+lane]=sum[0][l];
    }
    __syncthreads();
    if (w) return;
#pragma unroll
    for (int i=0; i<3; i++) {
#pragma unroll
        for (int l=0; l<4; l++) sum[0][l]+=scratch[(i*4+l)*32+lane];
    }
#pragma unroll
    for (int l=0; l<4; l++) {
        const int j=tile<16,8,int>::get_j(l);
        if (j<ncols) dst[j*stride+row+tile<16,8,int>::get_i(l)]=sum[0][l];
    }
#else
    GGML_UNUSED_VARS(x,y,dst,ncols,stride);
    NO_DEVICE_CODE;
#endif
}
