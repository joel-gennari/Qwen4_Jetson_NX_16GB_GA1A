#include "base.cuh"
#include "single.cuh"
#include <algorithm>
#include <vector>
#include <random>
#include <cstdio>
#include <cmath>
#include <cstring>
#define CHECK(x) do {cudaError_t e=(x); if(e!=cudaSuccess) {printf("CUDA %d %s\n",__LINE__,cudaGetErrorString(e)); exit(1);}}while(0)
template<class T> static T * mem(size_t bytes) { T *p; CHECK(cudaMalloc(&p,bytes)); return p; }
int main() {
    const int maxrows=248320;
    char * x=mem<char>(maxrows*1152);
    int4 * y=mem<int4>(8*MMQ_FEW_Q8_1_INT4*16);
    float *a=mem<float>(maxrows*8*4), *b=mem<float>(maxrows*8*4);
    std::mt19937 rng(12443);
    // 4096 distinct rows fill a contiguous matrix of the real byte size.
    std::vector<uint32_t> data(4096*1152/4);
    for(size_t i=0;i<data.size();i++) data[i]=i%36==0 ? 0x1c001c00u+(rng()&0x03ff03ffu) : rng();
    for(int i=0;i<maxrows;i+=4096) CHECK(cudaMemcpy(x+1152*i,data.data(),std::min(4096,maxrows-i)*1152,cudaMemcpyHostToDevice));
    for(size_t i=0;i<8*MMQ_FEW_Q8_1_INT4*4;i++) data[i]=i%(144*4)>=128*4 ? 0x24002c00u+(rng()&0x03ff03ffu) : rng();
    CHECK(cudaMemcpy(y,data.data(),8*MMQ_FEW_Q8_1_INT4*16,cudaMemcpyHostToDevice));
    cudaEvent_t e0,e1; CHECK(cudaEventCreate(&e0)); CHECK(cudaEventCreate(&e1));
    for(int rows : {12288,65536,248320}) {
        auto launch=[&](int mode,int n) {
            dim3 grid(rows/16),threads(32,4);
            switch(mode) {
                case -1: mul_mat_q_few<GGML_TYPE_Q4_K,1,1,false,false><<<grid,threads,36864>>>
                 (x,y,nullptr,nullptr,a,8,rows,n,1152,rows,1,0,0,1,0,0,true,nullptr); break;
#define TEST(M,B) case M: single2048<M><<<grid,threads,B>>>(x,y,b,n,rows); break
                TEST(0,18432); TEST(1,19456); TEST(2,18432); TEST(3,18688); TEST(4,18944); TEST(5,1536);
            }
        };
        for(int n=1;n<=8;n++) {
            if(rows!=12288 && n!=4) continue;
            int len=n*rows;
            std::vector<float> v(len),u(len);
            launch(-1,n); CHECK(cudaGetLastError()); CHECK(cudaMemcpy(v.data(),a,len*4,cudaMemcpyDeviceToHost));
            if(!std::isfinite(v[0]) || v[0]==0) return 3;
            for(int i=0;i<6;i++) {
                CHECK(cudaMemset(b,0xff,len*4));
                launch(i,n); CHECK(cudaGetLastError()); CHECK(cudaMemcpy(u.data(),b,len*4,cudaMemcpyDeviceToHost));
                int bad=0;
                for(int j=0;j<len;j++) if(!std::isfinite(u[j]) || std::memcmp(&u[j],&v[j],4)) ++bad;
                if(bad) {printf("FAIL %d rows %d cols mode %d bad %d / %d\n",rows,n,i,bad,len);return 4;}
            }
        }
        printf("OK rows %d parity all six\n",rows);
        for(int r=-1;r<7;r++) {
            float t[7];
            int it=rows==12288?8:2;
            for(int j=0;j<7;j++) {
                int m=(j+r+7)%7;
                CHECK(cudaEventRecord(e0)); for(int k=0;k<it;k++) launch(m-1,4);
                CHECK(cudaEventRecord(e1)); CHECK(cudaEventSynchronize(e1)); CHECK(cudaEventElapsedTime(&t[m],e0,e1));
            }
            if(r<0) continue;
            printf("%d",rows); for(float ms:t) printf(" %.3f",ms*1000/it); puts(""); fflush(stdout);
        }
    }
    return 0;
}
