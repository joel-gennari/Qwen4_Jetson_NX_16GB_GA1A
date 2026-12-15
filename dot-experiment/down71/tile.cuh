// Two 66, 74 or 82 byte blocks occupy an integral number of words.
// Read the 32 activation coefficients belonging to one lane per row.
template<ggml_type type, bool second, bool local>
static __device__ __forceinline__ float2 decode71(const void * x, const block_q8_1 * a,
        const block_q8_1 * b, int ib, int q, const uint32_t * table) {
    constexpr bool xs=type==GGML_TYPE_IQ2_XS, xxs=type==GGML_TYPE_IQ2_XXS;
    if constexpr (xxs) {
        if constexpr (second) return double15<2>(x,a,b,ib,2*q,table);
        return make_float2(single15<2>(x,a,ib,2*q,table),0.f);
    } else {
        static_assert(xs || type==GGML_TYPE_IQ2_S);
        using X=std::conditional_t<xs,block_iq2_xs,block_iq2_s>;
        static_assert(sizeof(X)==(xs ? 74 : 82));
        const X * blk=static_cast<const X *>(x)+ib;
        const auto * words=static_cast<const uint32_t *>(x)+(ib/2)*(sizeof(X)/2)+(ib&1)*(sizeof(X)/4);
        const int shift=(1+(ib&1))*16;
        const int k=xs ? 2*q : q, h=xs ? k+1 : k+8;
        const uint32_t lo=__funnelshift_rc(words[k],words[k+1],shift);
        const uint32_t hi=__funnelshift_rc(words[h],words[h+1],shift);
        unsigned qh=0;
        if constexpr (!xs) qh=blk->qh[q];
        const int scale=blk->scales[q];
        int s0=0,s1=0,t0=0,t1=0;
#pragma unroll
        for (int i=0;i<4;i++) {
            unsigned mag, flags;
            if constexpr (xs) {
                const unsigned code=((i<2 ? lo : hi)>>(16*(i%2)))&65535;
                mag=(local ? table : lut_iq2_xs)[code&511];
                flags=(local ? table+512 : flips7)[code>>9];
            } else {
                const unsigned idx=((lo>>(8*i))&255) | ((qh<<(8-2*i))&768);
                mag=(local ? table : lut_iq2_s)[idx];
                const unsigned bits=(hi>>(8*i))&255;
                flags=(((bits&85u)*0x104104u)&0x04040404u)
                    | (((bits&170u)*0x820820u)&0x40404040u);
            }
            const unsigned perm=mag|flags;
            const int v=__byte_perm(0x002b1908u,0x00d5e7f8u,perm);
            const int w=__byte_perm(0x002b1908u,0x00d5e7f8u,perm>>16);
            int &s=i<2 ? s0 : s1;
            s=ggml_cuda_dp4a(v,get_int_b4(a[q].qs,2*i),s);
            s=ggml_cuda_dp4a(w,get_int_b4(a[q].qs,2*i+1),s);
            if constexpr (second) {
                int &t=i<2 ? t0 : t1;
                t=ggml_cuda_dp4a(v,get_int_b4(b[q].qs,2*i),t);
                t=ggml_cuda_dp4a(w,get_int_b4(b[q].qs,2*i+1),t);
            }
        }
        const int ls0=scale&15,ls1=scale>>4;
        const float d=__half2float(blk->d);
        const int s=(s0*ls0+s1*ls1+(s0+s1)/2)/4;
        float other=0.f;
        if constexpr (second) {
            const int t=(t0*ls0+t1*ls1+(t0+t1)/2)/4;
            other=(d*__low2float(b[q].ds))*t;
        }
        return make_float2((d*__low2float(a[q].ds))*s,other);
    }
}

// One CTA owns a single assignment or pair of assignments to one expert.
// Consecutive lanes read consecutive activation words during cooperative copy.
template<ggml_type type, int warps, bool stage, bool local, int tiles>
static __global__ void __launch_bounds__(32*warps,1) down71(
        const void * x, const block_q8_1 * y, const int2 * plan, float * dst,
        uint32_t sx, uint32_t sy, uint32_t sd, uint32_t cx, uint32_t cy, uint32_t cd) {
    static_assert(sizeof(block_q8_1)==36 && QK_K==256 && QK8_1==32);
    static_assert(1024%(warps*tiles)==0);
    constexpr bool xxs=type==GGML_TYPE_IQ2_XXS;
    constexpr int entries=xxs ? 384 : !local ? 0 : type==GGML_TYPE_IQ2_XS ? 640 : 1024;
    __shared__ uint32_t table[entries ? entries : 1];
    __shared__ uint32_t scratch[stage ? 288 : 1];
    const int p=blockIdx.y, tid=threadIdx.y*32+threadIdx.x;
    const int side=threadIdx.x>>4, lane=threadIdx.x&15, bx=lane>>3;
    const int row=2*(blockIdx.x*warps*tiles+threadIdx.y)+side;
    ggml_cuda_pdl_sync();
    const int2 job=plan[p];
    if (job.x==-2) return;  // block-uniform
    float * out=dst+(p>>3)*sd+(p&7)*cd+row;
    if (job.x<0) {
#pragma unroll
        for (int j=0;j<tiles;j++) if (lane==side) out[2*j*warps]=0.f;
        return;
    }
    const block_q8_1 * a=y+(p>>3)*sy+(p&7)*cy;
    const int partner=job.y<0 ? p : job.y;
    const block_q8_1 * b=y+(partner>>3)*sy+(partner&7)*cy;
    if constexpr (stage) {
#pragma unroll
        for (int i=tid; i<144; i+=warps*32) {
            scratch[i]=reinterpret_cast<const uint32_t *>(a)[i];
            if (job.y>=0) scratch[i+144]=reinterpret_cast<const uint32_t *>(b)[i];
        }
        a=reinterpret_cast<const block_q8_1 *>(scratch);
        b=a+16;
    }
#pragma unroll
    for (int i=tid;i<entries;i+=warps*32) {
        if constexpr (xxs) table[i]= i<256 ? lut_iq2_xxs[i] : flips7[i-256];
        if constexpr (type==GGML_TYPE_IQ2_XS) table[i]=i<512 ? lut_iq2_xs[i] : flips7[i-512];
        if constexpr (type==GGML_TYPE_IQ2_S) table[i]=lut_iq2_s[i];
    }
    __syncthreads();
#pragma unroll
    for (int j=0;j<tiles;j++) {
        const int ib=job.x*cx+(row+2*j*warps)*sx+bx;
        float sum=0.f;
        if (job.y>=0) {
            const float2 pair=decode71<type,true,local>(x,a+8*bx,b+8*bx,ib,lane&7,table);
            sum+=pair.x;
            const float other=warp_reduce_sum<16>((0.f+pair.y)+0.f);
            if (lane==side) dst[(partner>>3)*sd+(partner&7)*cd+row+2*j*warps]=other;
        } else {
            sum+=decode71<type,false,local>(x,a+8*bx,nullptr,ib,lane&7,table).x;
        }
        sum=warp_reduce_sum<16>(sum+0.f);
        if (lane==side) out[2*j*warps]=sum;
    }
    ggml_cuda_pdl_lc();
}
