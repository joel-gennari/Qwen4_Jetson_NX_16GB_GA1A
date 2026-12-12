#include "base.cuh"
#include "q8.cuh"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

#define CHECK(x) do {cudaError_t e=(x); if(e!=cudaSuccess){printf("CUDA %d %s\n",__LINE__,cudaGetErrorString(e));exit(1);}} while(0)
template<class T> static T *alloc_device(size_t count) {
    T *p;
    CHECK(cudaMalloc(&p,count*sizeof(T)));
    return p;
}

int main() {
    constexpr int tensors=16, rows=260, units=32, xbytes=rows*8704, ysize=units*MMQ_FEW_Q8_1_INT4;
    constexpr int original=mmq_few_nbytes_shared(GGML_TYPE_Q8_0,1,1,false), reduced=34816;
    static_assert(original==69632 && MMQ_FEW_Q8_1_INT4==144);
    cudaDeviceProp prop;
    CHECK(cudaGetDeviceProperties(&prop,0));
    if (prop.major!=8 || prop.minor!=7 || prop.warpSize!=32) return 2;
    auto ref=mul_mat_q_few<GGML_TYPE_Q8_0,1,1,false,false>;
    CHECK(cudaFuncSetAttribute(ref,cudaFuncAttributeMaxDynamicSharedMemorySize,original));
    int before,after;
    CHECK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&before,ref,128,original));
    CHECK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&after,hc8192,128,reduced));
    printf("resident %d %d\n",before,after);

    std::mt19937 rng(819214);
    char *x=alloc_device<char>(tensors*xbytes);
    int4 *y=alloc_device<int4>(tensors*ysize);
    std::vector<uint16_t> weights(xbytes/2);
    std::vector<uint32_t> acts(ysize*4);
    for (int t=0;t<tensors;++t) {
        // Q8_0 has one FP16 scale per 32 int8s. D4 stores FP32 scales in
        // the last 16 int4s of each 144-int4 activation unit.
        for (size_t j=0;j<weights.size();++j)
            weights[j]=(j%17==0) ? 0x1c00u+(rng()&0x3ffu) : rng();
        for (size_t j=0;j<acts.size();++j)
            acts[j]=(j%(144*4)>=128*4) ? 0x3c000000u+(rng()&0x7fffffu) : rng();
        CHECK(cudaMemcpy(x+t*xbytes,weights.data(),xbytes,cudaMemcpyHostToDevice));
        CHECK(cudaMemcpy(y+t*ysize,acts.data(),ysize*sizeof(int4),cudaMemcpyHostToDevice));
    }
    constexpr int padded=272, span=8*padded, bytes=sizeof(float)*span;
    float *a=alloc_device<float>(span), *b=alloc_device<float>(span);
    std::vector<float> host[2]={std::vector<float>(span),std::vector<float>(span)};
    cudaEvent_t start,stop;
    CHECK(cudaEventCreate(&start)); CHECK(cudaEventCreate(&stop));
    const dim3 grid(17), threads(32,4);
    for (int n : {4,5}) {
        auto launch=[&](int mode,int t,int stride) {
            const char *xt=x+t*xbytes;
            const int4 *yt=y+t*ysize;
            if (mode) hc8192<<<grid,threads,reduced>>>(xt,yt,b,n,stride);
            else mul_mat_q_few<GGML_TYPE_Q8_0,1,1,false,false><<<grid,threads,original>>>
                (xt,yt,nullptr,nullptr,a,units,rows,n,8704,stride,1,0,0,1,0,0,true,nullptr);
        };
        for (int stride : {rows,padded}) for (int t=0;t<tensors;++t) {
            CHECK(cudaMemset(a,0xff,bytes)); CHECK(cudaMemset(b,0xff,bytes));
            launch(0,t,stride); launch(1,t,stride); CHECK(cudaGetLastError());
            CHECK(cudaMemcpy(host[0].data(),a,bytes,cudaMemcpyDeviceToHost));
            CHECK(cudaMemcpy(host[1].data(),b,bytes,cudaMemcpyDeviceToHost));
            for (int i=0;i<span;++i) {
                const uint32_t guard=0xffffffffu;
                const bool valid=i/stride<n && i%stride<rows;
                if ((valid ? !std::isfinite(host[0][i]) : std::memcmp(&host[0][i],&guard,4)!=0)
                    || std::memcmp(&host[0][i],&host[1][i],4)) {
                    printf("Mismatch %d %d %d\n",n,t,i);
                    return 3;
                }
            }
        }
        printf("parity %d %d\n",n,2*tensors*n*rows);
        for (int r=-4;r<20;++r) {
            float ms[2];
            for (int j=0;j<2;++j) {
                const int mode=(r+4+j)%2;
                CHECK(cudaEventRecord(start));
                for (int t=0;t<tensors;++t) launch(mode,t,rows);
                CHECK(cudaGetLastError());
                CHECK(cudaEventRecord(stop)); CHECK(cudaEventSynchronize(stop));
                CHECK(cudaEventElapsedTime(&ms[mode],start,stop));
            }
            if (r>=0) printf("timing %d %d %.3f %.3f\n",n,r,ms[0]*1000/tensors,ms[1]*1000/tensors);
        }
    }
    puts("complete");
    return 0;
}
